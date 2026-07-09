-- int_head_words_ranqueados.sql
-- For each head_word, finds the category where it appears most (the "home"),
-- and computes home_freq / home_share. Equivalent to idxmax + home_share in engine.py.

with freq as (
    select * from {{ ref('int_head_words_agregados') }}
),

ranqueado as (
    select
        head_word,
        categoria_nome,
        freq_cat,
        sum(freq_cat) over (partition by head_word) as freq_total,
        row_number() over (
            partition by head_word
            order by freq_cat desc
        ) as posicao
    from freq
),

final as (
    select
        head_word,
        categoria_nome as categoria_sugerida,
        freq_cat as home_freq,
        freq_total,
        round(freq_cat * 1.0 / freq_total, 3) as home_share
    from ranqueado
    where posicao = 1
)

select * from final
