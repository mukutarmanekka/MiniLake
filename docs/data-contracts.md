# Data contracts

The sample `orders` dataset uses this contract:

| Field | Required | Rule |
|---|---:|---|
| order_id | yes | Unique within batch |
| customer_id | yes | Non-empty |
| order_date | yes | ISO date YYYY-MM-DD |
| amount | yes | Numeric and non-negative |
| region | no | Preserved from source |

Invalid records are written to quarantine with row number, field, validation code and message. Bronze retains the original source so data can be reprocessed after rules change.
