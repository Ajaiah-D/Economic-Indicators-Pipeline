-- the page expects all ten series; fewer means ingestion or the transform dropped one
select count(distinct label) as n
from {{ ref('context_dashboard') }}
having count(distinct label) <> 10
