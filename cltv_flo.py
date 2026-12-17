############################################
# FLO - BG-NBD ve Gamma-Gamma ile CLTV Tahmini
############################################
# İş Problemi
# FLO satış ve pazarlama faaliyetleri için roadmap belirlemek istemektedir.
# Şirketin orta-uzun vadeli plan yapabilmesi için var olan müşterilerin
# gelecekte şirkete sağlayacakları potansiyel değerin tahmin edilmesi gerekmektedir.
#
# Veri seti: Son alışverişlerini 2020-2021 yıllarında OmniChannel (hem online hem
# offline) olarak yapan müşterilerin geçmiş alışveriş davranışları.
#
# master_id                         : Eşsiz müşteri numarası
# order_channel                     : Alışveriş yapılan platform kanalı (Android, iOS, Desktop, Mobile, Offline)
# last_order_channel                : En son alışverişin yapıldığı kanal
# first_order_date                  : Müşterinin yaptığı ilk alışveriş tarihi
# last_order_date                   : Müşterinin yaptığı son alışveriş tarihi
# last_order_date_online            : Müşterinin online platformda yaptığı son alışveriş tarihi
# last_order_date_offline           : Müşterinin offline platformda yaptığı son alışveriş tarihi
# order_num_total_ever_online       : Online platformda yaptığı toplam alışveriş sayısı
# order_num_total_ever_offline      : Offline'da yaptığı toplam alışveriş sayısı
# customer_value_total_ever_offline : Offline alışverişlerde ödediği toplam ücret
# customer_value_total_ever_online  : Online alışverişlerde ödediği toplam ücret
# interested_in_categories_12       : Son 12 ayda alışveriş yaptığı kategoriler

import argparse
import datetime as dt

import pandas as pd
from lifetimes import BetaGeoFitter, GammaGammaFitter

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
pd.set_option("display.float_format", lambda x: "%.3f" % x)


def outlier_threshold(dataframe, variable, q1=0.01, q3=0.99):
    quartile_1 = dataframe[variable].quantile(q1)
    quartile_3 = dataframe[variable].quantile(q3)
    iqr = quartile_3 - quartile_1
    up_limit = quartile_3 + 1.5 * iqr
    low_limit = quartile_1 - 1.5 * iqr
    return low_limit, round(up_limit)


def replace_with_threshold(dataframe, variable):
    low_limit, up_limit = outlier_threshold(dataframe, variable)
    dataframe.loc[dataframe[variable] < low_limit, variable] = low_limit
    dataframe.loc[dataframe[variable] > up_limit, variable] = up_limit


###########################
# Veri Hazırlama
###########################

def prepare_data(dataframe):
    df = dataframe.copy()
    outlier_cols = ["order_num_total_ever_online", "order_num_total_ever_offline",
                    "customer_value_total_ever_offline", "customer_value_total_ever_online"]
    for col in outlier_cols:
        df[col] = df[col].astype(float)
        replace_with_threshold(df, col)

    # Omnichannel müşteriler hem online hem offline alışveriş yapıyor
    df["total_num_order"] = df["order_num_total_ever_online"] + df["order_num_total_ever_offline"]
    df["total_value_customer"] = df["customer_value_total_ever_offline"] + df["customer_value_total_ever_online"]

    date_columns = df.columns[df.columns.str.contains("date")]
    df[date_columns] = df[date_columns].apply(pd.to_datetime)
    return df


###########################
# CLTV Veri Yapısı
###########################
# recency : Son satın alma ile ilk satın alma arasındaki süre (haftalık)
# T       : Analiz tarihi ile ilk satın alma arasındaki süre (haftalık)
# frequency: Toplam satın alma sayısı
# monetary: Satın alma başına ortalama kazanç

def create_cltv_df(df, analysis_date):
    cltv_df = pd.DataFrame()
    cltv_df["customer_id"] = df["master_id"]
    cltv_df["recency_cltv_weekly"] = (df["last_order_date"] - df["first_order_date"]).dt.days / 7
    cltv_df["T_weekly"] = (analysis_date - df["first_order_date"]).dt.days / 7
    cltv_df["frequency"] = df["total_num_order"].round().astype(int)
    cltv_df["monetary_cltv_avg"] = df["total_value_customer"] / df["total_num_order"]
    cltv_df = cltv_df[cltv_df["frequency"] > 1]
    return cltv_df


def create_cltv(dataframe, months=6, analysis_date=None):
    df = prepare_data(dataframe)
    if analysis_date is None:
        analysis_date = df["last_order_date"].max() + dt.timedelta(days=2)
    cltv_df = create_cltv_df(df, analysis_date)

    # BG-NBD
    bgf = BetaGeoFitter(penalizer_coef=0.001)
    bgf.fit(cltv_df["frequency"], cltv_df["recency_cltv_weekly"], cltv_df["T_weekly"])

    # Haftalık veri: 3 ay = 12 hafta, 6 ay = 24 hafta
    cltv_df["exp_sales_3_month"] = bgf.predict(4 * 3, cltv_df["frequency"],
                                               cltv_df["recency_cltv_weekly"], cltv_df["T_weekly"])
    cltv_df["exp_sales_6_month"] = bgf.predict(4 * 6, cltv_df["frequency"],
                                               cltv_df["recency_cltv_weekly"], cltv_df["T_weekly"])

    # Gamma-Gamma
    ggf = GammaGammaFitter(penalizer_coef=0.01)
    ggf.fit(cltv_df["frequency"], cltv_df["monetary_cltv_avg"])
    cltv_df["exp_average_value"] = ggf.conditional_expected_average_profit(cltv_df["frequency"],
                                                                           cltv_df["monetary_cltv_avg"])

    # CLTV
    cltv_df["cltv"] = ggf.customer_lifetime_value(bgf,
                                                  cltv_df["frequency"],
                                                  cltv_df["recency_cltv_weekly"],
                                                  cltv_df["T_weekly"],
                                                  cltv_df["monetary_cltv_avg"],
                                                  time=months,
                                                  freq="W",
                                                  discount_rate=0.01)

    cltv_df["cltv_segment"] = pd.qcut(cltv_df["cltv"], 4, labels=["D", "C", "B", "A"])
    return cltv_df.sort_values("cltv", ascending=False)


def main():
    parser = argparse.ArgumentParser(description="FLO müşterileri için CLTV tahmini")
    parser.add_argument("--data", default="flo_data_20k.csv", help="flo_data_20k.csv yolu")
    parser.add_argument("--months", type=int, default=6)
    parser.add_argument("--date", default="2021-06-01", help="Analiz tarihi (varsayılan: 2021-06-01)")
    args = parser.parse_args()

    df_ = pd.read_csv(args.data)
    cltv_df = create_cltv(df_, months=args.months, analysis_date=pd.to_datetime(args.date))

    print(cltv_df.head(10))
    print("\nSegment özeti:")
    print(cltv_df.groupby("cltv_segment", observed=True).agg(
        customers=("cltv", "count"),
        recency_weeks=("recency_cltv_weekly", "mean"),
        frequency=("frequency", "mean"),
        monetary=("monetary_cltv_avg", "mean"),
        cltv_mean=("cltv", "mean"),
    ).sort_index(ascending=False))

    cltv_df.to_csv("cltv_prediction.csv", index=False)


if __name__ == "__main__":
    main()
