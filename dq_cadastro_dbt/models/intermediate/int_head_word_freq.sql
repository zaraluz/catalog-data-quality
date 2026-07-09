-- int_head_word_freq.sql
-- Counts how many times each head_word appears in each category.
-- Equivalent to "freq = base.groupby(['head_word','categoria_nome']).size()" in engine.py

select
    head_word,
    categoria_nome,
    count(*) as freq_cat
from {{ ref('int_produto_categoria') }}
group by head_word, categoria_nome