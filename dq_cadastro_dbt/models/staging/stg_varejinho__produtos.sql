-- stg_varejinho__produtos.sql
-- 1-to-1 staging of the raw `produto` source table: only whitespace
-- trimming and primary key renaming, no business logic.

with source as (
    select * from {{ source('varejinho', 'produto') }}
),

renamed as (
    select
        id as produto_id,
        trim(descricaocompleta) as descricaocompleta,
        mercadologico1,
        mercadologico2,
        mercadologico3,
        mercadologico4,
        mercadologico5
    from source
)

select * from renamed
