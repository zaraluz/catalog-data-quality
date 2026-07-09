-- int_produtos_categorizados.sql
-- Resolves each product's category at the analysis level (2) and extracts
-- the head_word (1st word) and 2nd word of the description, for compound-name detection.

with produto as (
    select * from {{ ref('stg_varejinho__produtos') }}
),

categoria as (
    select *
    from {{ ref('stg_varejinho__mercadologicos') }}
    where nivel = 2
),

produto_com_chave as (
    select
        produto_id,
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
),

final as (
    -- produto_id is renamed back to `id` here: it's the public contract the
    -- mart (and the Streamlit app downstream) already relies on.
    select
        produto_com_chave.produto_id as id,
        produto_com_chave.descricaocompleta,
        categoria_com_chave.categoria_nome,
        element_at(produto_com_chave.palavras, 1) as head_word,
        element_at(produto_com_chave.palavras, 2) as segunda_palavra
    from produto_com_chave
    left join categoria_com_chave
        on produto_com_chave.chave_categoria = categoria_com_chave.chave_categoria
    where length(element_at(produto_com_chave.palavras, 1)) >= 3
)

select * from final
