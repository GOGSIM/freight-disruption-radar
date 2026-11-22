SELECT commodity_id::text,commodity,total_flows,assigned_flows,exposed_flows,
       total_tonnage::double precision,exposed_tonnage::double precision
FROM analytics.freight_exposure(%(run_id)s,%(freight_release_id)s,
     %(assignment_version)s,%(period_start)s,%(period_end)s)
ORDER BY commodity_id;
