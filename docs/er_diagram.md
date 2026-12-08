# Entity-relationship diagram

Star schema: one fact table, four dimensions. GitHub renders the Mermaid block below.

```mermaid
erDiagram
    Dim_Time     ||--o{ Fact_Fire : time_key
    Dim_Location ||--o{ Fact_Fire : location_key
    Dim_Ecology  ||--o{ Fact_Fire : ecology_key
    Dim_Cause    ||--o{ Fact_Fire : cause_key
    Fact_Fire {
        int fire_key PK
        text fire_id_source
        int time_key FK
        int location_key FK
        int ecology_key FK
        int cause_key FK
        real area_ha
        int detection_delay_days
        real latitude
        real longitude
        text size_category
    }
    Dim_Time {
        int time_key PK
        int year
        text season
        text month_name
        text decade
    }
    Dim_Location {
        int location_key PK
        text province_code
        text province_name
        text region
        text location_type
    }
    Dim_Ecology {
        int ecology_key PK
        int ecozone
        text ecozone_name
        int ecoregion
        int ecodistrict
    }
    Dim_Cause {
        int cause_key PK
        text cause_code
        text cause_label
        text cause_group
    }
```
