type == "array" and length > 0 and length <= 10000 and
all(.[];
  (.id | type == "string" and length > 0 and length <= 128) and
  (.severity | IN("OK", "INFO", "WARN", "DEBUG", "LOW", "MEDIUM", "HIGH", "CRITICAL")) and
  (.finding | type == "string" and length > 0 and length <= 15000) and
  (if (.severity | IN("LOW", "MEDIUM", "HIGH", "CRITICAL"))
    then ((.ip | type == "string") and (.ip | split("/") | last == $ip) and (.port == $port))
    else true end)
) and
([.[] | select(.severity | IN("LOW", "MEDIUM", "HIGH", "CRITICAL"))] | length <= 25)
