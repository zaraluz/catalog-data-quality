-- int_categorias_mapeadas.sql
-- Lookup: category name (level 2) -> department name (level 1).
-- Guarantees 1 row per category even if the catalog has duplicate names
-- across different codes (same issue documented with PEIXARIA / fish market).

with nivel1 as (
    select
        cast(mercadologico1 as varchar) as codigo_departamento,
        descricao as departamento
    from {{ ref('stg_varejinho__mercadologicos') }}
    where nivel = 1
),

nivel2 as (
    select
        cast(mercadologico1 as varchar) as codigo_departamento,
        descricao as categoria_nome
    from {{ ref('stg_varejinho__mercadologicos') }}
    where nivel = 2
),

combinado as (
    select
        nivel2.categoria_nome,
        nivel1.departamento,
        row_number() over (
            partition by nivel2.categoria_nome
            order by nivel2.codigo_departamento
        ) as posicao
    from nivel2
    left join nivel1
        on nivel2.codigo_departamento = nivel1.codigo_departamento
),

final as (
    select categoria_nome, departamento
    from combinado
    where posicao = 1
)

select * from final
