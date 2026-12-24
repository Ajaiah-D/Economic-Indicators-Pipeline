select label, date, count(*) as n
from {{ ref('context_dashboard') }}
group by label, date
having count(*) > 1
