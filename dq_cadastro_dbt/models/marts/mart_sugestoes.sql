-- mart_sugestoes.sql
-- Joins each product with its head_word's home category, applies the
-- confidence filters and the usage-category exclusion, and builds the final
-- output. Equivalent to the final block of executar() in engine.py.
with produto as (
    select * from {{ ref('int_produto_categoria') }}
),

home as (
    select * from {{ ref('int_head_word_home') }}
),

departamento as (
    select * from {{ ref('int_categoria_departamento') }}
),

sugestoes as (
    select
        p.id,
        p.descricaocompleta,
        p.categoria_nome as categoria_atual,
        h.categoria_sugerida,
        p.head_word,
        p.segunda_palavra,
        h.home_freq,
        h.home_share
    from produto p
    inner join home h
        on p.head_word = h.head_word
    where
        h.categoria_sugerida != p.categoria_nome
        and h.home_freq >= 5
        and h.home_share >= 0.6
        and p.categoria_nome not in (
            'USO CONSUMO', 'LIGHT', 'DIET',
            'ARTIGOS NATALINOS', 'ATIVO IMOBILIZADO', 'BEBIDAS ALTO RISCO'
        )
)

select
    s.*,
    dep_atual.departamento as departamento_atual,
    dep_sugerida.departamento as departamento_sugerido,
    case
        when s.segunda_palavra in ('de', 'do', 'da', 'com', 'tipo', 'sabor')
            then 'revisar_composto'
        else 'ok'
    end as alerta
from sugestoes s
left join departamento dep_atual
    on s.categoria_atual = dep_atual.categoria_nome
left join departamento dep_sugerida
    on s.categoria_sugerida = dep_sugerida.categoria_nome
order by s.home_share desc, s.home_freq desc