-- int_head_words_agregados.sql
-- Counts how many times each head_word appears in each category.
-- Equivalent to "freq = base.groupby(['head_word','categoria_nome']).size()" in engine.py

with produtos_categorizados as (
    select * from {{ ref('int_produtos_categorizados') }}
),

final as (
    select
        head_word,
        categoria_nome,
        count(*) as freq_cat
    from produtos_categorizados
    group by head_word, categoria_nome
)

select * from final
