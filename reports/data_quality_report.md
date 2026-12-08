# Data Quality Report (Team 2 — Profiling)
- **Generated at (UTC):** 2026-12-08T01:14:55.498399+00:00
- **Rule:** All metrics below are computed directly from actual interim datasets (no manual estimates).

## Source: `xml`
- **Total rows:** 5414
- **Total columns:** 51
- **Exact duplicate rows:** 0
- **Duplicate keys (`normalized_planet_name`):** 0

### Column Missingness & Data Types
| Column | Dtype | Non-Null | Missing | Missing % |
|---|---|---:|---:|---:|
| `planet_name` | `str` | 5414 | 0 | 0.00% |
| `normalized_planet_name` | `float64` | 0 | 5414 | 100.00% |
| `host_star` | `str` | 5396 | 18 | 0.33% |
| `discovery_year` | `float64` | 5405 | 9 | 0.17% |
| `discovery_method` | `str` | 5404 | 10 | 0.18% |
| `mass_jupiter` | `float64` | 2777 | 2637 | 48.71% |
| `radius_jupiter` | `float64` | 4166 | 1248 | 23.05% |
| `orbital_period_days` | `float64` | 5106 | 308 | 5.69% |
| `distance_ly` | `float64` | 0 | 5414 | 100.00% |
| `source` | `str` | 5414 | 0 | 0.00% |
| `source_record_id` | `str` | 5414 | 0 | 0.00% |
| `source_file_or_url` | `str` | 5414 | 0 | 0.00% |
| `retrieved_at_utc` | `str` | 5414 | 0 | 0.00% |
| `system_name` | `str` | 5414 | 0 | 0.00% |
| `right_ascension` | `str` | 5405 | 9 | 0.17% |
| `declination` | `str` | 5405 | 9 | 0.17% |
| `system_distance_pc` | `float64` | 5186 | 228 | 4.21% |
| `constellation` | `str` | 5405 | 9 | 0.17% |
| `host_object_type` | `str` | 5414 | 0 | 0.00% |
| `host_star_aliases` | `str` | 5414 | 0 | 0.00% |
| `host_star_mass_solar` | `float64` | 5122 | 292 | 5.39% |
| `host_star_radius_solar` | `float64` | 4781 | 633 | 11.69% |
| `host_star_temperature_k` | `float64` | 4832 | 582 | 10.75% |
| `host_star_metallicity` | `float64` | 3827 | 1587 | 29.31% |
| `host_star_spectral_type` | `str` | 1946 | 3468 | 64.06% |
| `host_star_age_gyr` | `float64` | 595 | 4819 | 89.01% |
| `host_star_mag_v` | `float64` | 2745 | 2669 | 49.30% |
| `planet_aliases` | `str` | 5414 | 0 | 0.00% |
| `planet_list` | `str` | 5414 | 0 | 0.00% |
| `planet_temperature_k` | `float64` | 1636 | 3778 | 69.78% |
| `semimajor_axis_au` | `float64` | 2813 | 2601 | 48.04% |
| `eccentricity` | `float64` | 2175 | 3239 | 59.83% |
| `inclination_deg` | `float64` | 1716 | 3698 | 68.30% |
| `periastron_deg` | `float64` | 1013 | 4401 | 81.29% |
| `periastron_time_bjd` | `float64` | 202 | 5212 | 96.27% |
| `longitude_deg` | `float64` | 43 | 5371 | 99.21% |
| `ascending_node_deg` | `float64` | 52 | 5362 | 99.04% |
| `discovery_last_update` | `str` | 5409 | 5 | 0.09% |
| `is_transiting` | `float64` | 4061 | 1353 | 24.99% |
| `description` | `str` | 5044 | 370 | 6.83% |
| `mass_error_minus` | `float64` | 1852 | 3562 | 65.79% |
| `mass_error_plus` | `float64` | 1852 | 3562 | 65.79% |
| `mass_type` | `str` | 263 | 5151 | 95.14% |
| `mass_upper_limit` | `float64` | 68 | 5346 | 98.74% |
| `mass_unit` | `str` | 5414 | 0 | 0.00% |
| `radius_error_minus` | `float64` | 3583 | 1831 | 33.82% |
| `radius_error_plus` | `float64` | 3583 | 1831 | 33.82% |
| `radius_upper_limit` | `float64` | 7 | 5407 | 99.87% |
| `radius_unit` | `str` | 5414 | 0 | 0.00% |
| `period_error_minus` | `float64` | 4338 | 1076 | 19.87% |
| `period_error_plus` | `float64` | 4338 | 1076 | 19.87% |

### Numeric Ranges (Actual Values)
| Column | Min | Median | Max | Non-Positive Count (<=0) |
|---|---:|---:|---:|---:|
| `discovery_year` | 1781 | 2016 | 2023 | 0 |
| `mass_jupiter` | 7.758e-06 | 0.463 | 263 | 0 |
| `radius_jupiter` | 0.0023 | 0.2205 | 6 | 0 |
| `orbital_period_days` | 0.06512 | 11.64 | 8.04e+06 | 0 |
| `distance_ly` | N/A | N/A | N/A | 0 |

## Source: `nasa`
- **Total rows:** 40432
- **Total columns:** 26
- **Exact duplicate rows:** 0
- **Duplicate keys (`normalized_planet_name`):** 0

### Column Missingness & Data Types
| Column | Dtype | Non-Null | Missing | Missing % |
|---|---|---:|---:|---:|
| `planet_name` | `str` | 40432 | 0 | 0.00% |
| `normalized_planet_name` | `float64` | 0 | 40432 | 100.00% |
| `host_star` | `str` | 40432 | 0 | 0.00% |
| `discovery_year` | `int64` | 40432 | 0 | 0.00% |
| `discovery_method` | `str` | 40432 | 0 | 0.00% |
| `mass_jupiter` | `float64` | 7705 | 32727 | 80.94% |
| `radius_jupiter` | `float64` | 27901 | 12531 | 30.99% |
| `orbital_period_days` | `float64` | 37030 | 3402 | 8.41% |
| `distance_ly` | `float64` | 0 | 40432 | 100.00% |
| `source` | `str` | 40432 | 0 | 0.00% |
| `source_record_id` | `str` | 40432 | 0 | 0.00% |
| `source_file_or_url` | `str` | 40432 | 0 | 0.00% |
| `retrieved_at_utc` | `str` | 40432 | 0 | 0.00% |
| `pl_name` | `str` | 40432 | 0 | 0.00% |
| `hostname` | `str` | 40432 | 0 | 0.00% |
| `disc_year` | `int64` | 40432 | 0 | 0.00% |
| `discoverymethod` | `str` | 40432 | 0 | 0.00% |
| `pl_bmassj` | `float64` | 7705 | 32727 | 80.94% |
| `pl_radj` | `float64` | 27901 | 12531 | 30.99% |
| `pl_orbper` | `float64` | 37030 | 3402 | 8.41% |
| `sy_dist` | `float64` | 39576 | 856 | 2.12% |
| `default_flag` | `int64` | 40432 | 0 | 0.00% |
| `pl_refname` | `str` | 40432 | 0 | 0.00% |
| `pl_rade` | `float64` | 27901 | 12531 | 30.99% |
| `pl_insol` | `float64` | 17551 | 22881 | 56.59% |
| `pl_eqt` | `float64` | 17797 | 22635 | 55.98% |

### Numeric Ranges (Actual Values)
| Column | Min | Median | Max | Non-Positive Count (<=0) |
|---|---:|---:|---:|---:|
| `discovery_year` | 1992 | 2016 | 2026 | 0 |
| `mass_jupiter` | 4.72e-05 | 0.59 | 290 | 0 |
| `radius_jupiter` | 0.02409 | 0.2061 | 382.1 | 0 |
| `orbital_period_days` | 0.09071 | 10.29 | 4.02e+08 | 0 |
| `distance_ly` | N/A | N/A | N/A | 0 |
| `pl_rade` | 0.27 | 2.31 | 4283 | 0 |
| `pl_insol` | 0.0003 | 86.5 | 5.819e+04 | 0 |
| `pl_eqt` | 34 | 799 | 4050 | 0 |

## Source: `wikipedia`
- **Total rows:** 89
- **Total columns:** 18
- **Exact duplicate rows:** 0
- **Duplicate keys (`normalized_planet_name`):** 3

### Column Missingness & Data Types
| Column | Dtype | Non-Null | Missing | Missing % |
|---|---|---:|---:|---:|
| `planet_name` | `str` | 89 | 0 | 0.00% |
| `normalized_planet_name` | `str` | 89 | 0 | 0.00% |
| `host_star` | `str` | 44 | 45 | 50.56% |
| `discovery_year` | `float64` | 0 | 89 | 100.00% |
| `discovery_method` | `float64` | 0 | 89 | 100.00% |
| `mass_jupiter` | `float64` | 66 | 23 | 25.84% |
| `radius_jupiter` | `float64` | 64 | 25 | 28.09% |
| `orbital_period_days` | `float64` | 89 | 0 | 0.00% |
| `distance_ly` | `float64` | 89 | 0 | 0.00% |
| `source` | `str` | 89 | 0 | 0.00% |
| `source_record_id` | `str` | 89 | 0 | 0.00% |
| `source_file_or_url` | `str` | 89 | 0 | 0.00% |
| `retrieved_at_utc` | `str` | 89 | 0 | 0.00% |
| `raw_footnotes` | `str` | 4 | 85 | 95.51% |
| `planet_designation_letter` | `str` | 85 | 4 | 4.49% |
| `has_catalog_prefix` | `bool` | 89 | 0 | 0.00% |
| `has_bracket_note` | `bool` | 89 | 0 | 0.00% |
| `name_token_count` | `int64` | 89 | 0 | 0.00% |

### Numeric Ranges (Actual Values)
| Column | Min | Median | Max | Non-Positive Count (<=0) |
|---|---:|---:|---:|---:|
| `discovery_year` | N/A | N/A | N/A | 0 |
| `mass_jupiter` | 0.107 | 2.925 | 9.7 | 0 |
| `radius_jupiter` | 0.533 | 1.53 | 2.49 | 0 |
| `orbital_period_days` | 1.04 | 40.6 | 687 | 0 |
| `distance_ly` | 0 | 64 | 2964 | 2 |
