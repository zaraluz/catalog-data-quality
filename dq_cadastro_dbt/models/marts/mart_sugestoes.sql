-- mart_sugestoes.sql
-- Joins each product with its head_word's home category, applies the
-- confidence filters and the usage-category exclusion, and builds the final
-- output. Equivalent to the final block of executar() in engine.py.
with produto as (
    select * from {{ ref('int_produtos_categorizados') }}
),

home as (
    select * from {{ ref('int_head_words_ranqueados') }}
),

departamento as (
    select * from {{ ref('int_categorias_mapeadas') }}
),

sugestoes as (
    select
        produto.id,
        produto.descricaocompleta,
        produto.categoria_nome as categoria_atual,
        home.categoria_sugerida,
        produto.head_word,
        produto.segunda_palavra,
        home.home_freq,
        home.home_share
    from produto
    inner join home
        on produto.head_word = home.head_word
    where
        home.categoria_sugerida != produto.categoria_nome
        and home.home_freq >= 5
        and home.home_share >= 0.6
        and produto.categoria_nome not in (
            'USO CONSUMO', 'LIGHT', 'DIET',
            'ARTIGOS NATALINOS', 'ATIVO IMOBILIZADO', 'BEBIDAS ALTO RISCO'
        )
),

final as (
    select
        sugestoes.*,
        dep_atual.departamento as departamento_atual,
        dep_sugerida.departamento as departamento_sugerido,
        case
            when sugestoes.segunda_palavra in ('de', 'do', 'da', 'com', 'tipo', 'sabor')
                then 'revisar_composto'
            else 'ok'
        end as alerta
    from sugestoes
    left join departamento as dep_atual
        on sugestoes.categoria_atual = dep_atual.categoria_nome
    left join departamento as dep_sugerida
        on sugestoes.categoria_sugerida = dep_sugerida.categoria_nome
    order by sugestoes.home_share desc, sugestoes.home_freq desc
)

select * from final
