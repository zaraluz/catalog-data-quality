-- No suggestion should have a usage-based category as categoria_atual
-- (USO CONSUMO, LIGHT, DIET, etc). If this query returns any row,
-- the test fails -- meaning there's a real exclusion bug in the pipeline.

select *
from {{ ref('mart_sugestoes') }}
where categoria_atual in (
    'USO CONSUMO', 'LIGHT', 'DIET',
    'ARTIGOS NATALINOS', 'ATIVO IMOBILIZADO', 'BEBIDAS ALTO RISCO'
)