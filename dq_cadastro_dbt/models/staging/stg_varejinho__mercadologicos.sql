-- stg_varejinho__mercadologicos.sql
-- 1-to-1 staging of the raw `mercadologico` source table: only whitespace
-- trimming, no business logic. No single-column primary key here -- each
-- row is identified by the (nivel, mercadologico1..5) combination.

with source as (
    select * from {{ source('varejinho', 'mercadologico') }}
),

renamed as (
    select
        nivel,
        trim(descricao) as descricao,
        mercadologico1,
        mercadologico2,
        mercadologico3,
        mercadologico4,
        mercadologico5
    from source
)

select * from renamed
