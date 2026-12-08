WITH eventi AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS data,
    device.category AS dispositivo,
    event_name,
    CONCAT(
      user_pseudo_id, '-',
      CAST((SELECT value.int_value FROM UNNEST(event_params)
            WHERE key = 'ga_session_id') AS STRING)
    ) AS sessione
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX = @giorno
)
SELECT
  data,
  dispositivo,
  COUNT(*) AS eventi,
  COUNTIF(sessione IS NULL) AS eventi_senza_sessione,
  COUNT(DISTINCT sessione) AS sessioni,
  COUNT(DISTINCT IF(event_name = 'view_item', sessione, NULL)) AS sessioni_view_item,
  COUNT(DISTINCT IF(event_name = 'add_to_cart', sessione, NULL)) AS sessioni_add_to_cart,
  COUNT(DISTINCT IF(event_name = 'begin_checkout', sessione, NULL)) AS sessioni_begin_checkout,
  COUNT(DISTINCT IF(event_name = 'purchase', sessione, NULL)) AS sessioni_purchase,
  SAFE_DIVIDE(
    COUNT(DISTINCT IF(event_name = 'purchase', sessione, NULL)),
    COUNT(DISTINCT sessione)
  ) AS conversione
FROM eventi
GROUP BY data, dispositivo
ORDER BY dispositivo