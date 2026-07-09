-- int_produto_categoria.sql
-- Resolves each product's category at the analysis level (2) and extracts
-- the head_word (1st word) and 2nd word of the description, for compound-name detection.

with produto as (
    select * from {{ ref('stg_produto') }}
),

categoria as (
    select *
    from {{ ref('stg_mercadologico') }}
    where nivel = 2
),

produto_com_chave as (
    select
        id,
        descricaocompleta,
        cast(mercadologico1 as varchar) || '|' || cast(mercadologico2 as varchar) as chave_categoria,
        regexp_extract_all(lower(descricaocompleta), '[a-zà-ÿ]+') as palavras
    from produto
),

categoria_com_chave as (
    select
        cast(mercadologico1 as varchar) || '|' || cast(mercadologico2 as varchar) as chave_categoria,
        descricao as categoria_nome
    from categoria
)

select
    p.id,
    p.descricaocompleta,
    c.categoria_nome,
    element_at(p.palavras, 1) as head_word,
    element_at(p.palavras, 2) as segunda_palavra
from produto_com_chave p
left join categoria_com_chave c
    on p.chave_categoria = c.chave_categoria
where length(element_at(p.palavras, 1)) >= 3