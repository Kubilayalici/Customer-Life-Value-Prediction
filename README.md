# FLO Customer Lifetime Value Prediction

Predicts the 6-month customer lifetime value (CLTV) of FLO's omnichannel customers (shoppers who buy both online and in store) and splits them into A-D segments. The goal is to give the sales and marketing team a basis for medium-term planning: who to retain, who to grow, where not to spend.

## Data

`flo_data_20k.csv`: about 20k customers whose last purchase was in 2020-2021. One row per customer with first/last order dates, online and offline order counts and total spend. The dataset was provided in the Miuul CRM Analytics course and is not shared in this repo.

## Steps

1. **Outliers:** order counts and spend are capped at limits based on the 1st/99th percentiles.
2. **Omnichannel totals:** `total_num_order` and `total_value_customer` = online + offline.
3. **CLTV table** (analysis date 2021-06-01):
   - `recency_cltv_weekly`: weeks between first and last purchase
   - `T_weekly`: weeks since first purchase
   - `frequency`: total orders (customers with 2+ orders)
   - `monetary_cltv_avg`: average spend per order
4. **BG-NBD:** expected number of purchases in the next 3 and 6 months.
5. **Gamma-Gamma:** expected average order value.
6. **CLTV (6 months)** and quartile segments, A = top 25%.

## Run

```bash
pip install -r requirements.txt
python cltv_flo.py --data flo_data_20k.csv --months 6
```

The script prints the top customers and a segment summary and writes `cltv_prediction.csv`. The notebook `cltv_prediction.ipynb` contains the same analysis step by step.

## How the segments can be used

- **A:** highest expected value; keep them engaged with loyalty perks rather than discounts.
- **B:** close to A; cross-sell in the categories they already buy.
- **C/D:** low expected value; cheaper channels (email/SMS) and reactivation campaigns.
