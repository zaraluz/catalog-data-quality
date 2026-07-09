-- int_categoria_departamento.sql
-- Lookup: category name (level 2) -> department name (level 1).
-- Guarantees 1 row per category even if the catalog has duplicate names
-- across different codes (same issue documented with PEIXARIA / fish market).

with nivel1 as (
    select
        cast(mercadologico1 as varchar) as codigo_departamento,
        descricao as departamento
    from {{ ref('stg_mercadologico') }}
    where nivel = 1
),

nivel2 as (
    select
        cast(mercadologico1 as varchar) as codigo_departamento,
        descricao as categoria_nome
    from {{ ref('stg_mercadologico') }}
    where nivel = 2
),

combinado as (
    select
        n2.categoria_nome,
        n1.departamento,
        row_number() over (
            partition by n2.categoria_nome
            order by n2.codigo_departamento
        ) as posicao
    from nivel2 n2
    left join nivel1 n1
        on n2.codigo_departamento = n1.codigo_departamento
)

select categoria_nome, departamento
from combinado
where posicao = 1