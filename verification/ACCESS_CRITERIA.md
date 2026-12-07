# What counts as "energy access" spending

There is no OECD or bank code for energy access, so ACCESS decides project by project. A project (or the part of it) counts as access if it focuses on at least one of the seven criteria below. They follow the criteria used by CAFOD and ODI in *UK overseas energy support 2010–17* (Sources and methodology note), which adapted Oil Change International's criteria. Like CAFOD/ODI, we do not require formal access targets, and we include indirect support such as policy or research when it is aimed at access.

| Code | Criterion |
|---|---|
| A1 | New electricity connections or energy services, such as clean cookstoves, for low-income households (a targeted number of connections). |
| A2 | Electricity services important to poor people, such as health clinics, schools or telecommunications. |
| A3 | Improving reliability in an area that mostly serves low-income households, or services important to the poor, where supply is intermittent or unreliable. |
| A4 | Making energy affordable to the poor, such as safety nets or subsidies targeted at access rather than consumption (tariff increases for cost recovery alone do not count). |
| A5 | Productive uses in energy-poor communities, such as power for smallholder farmers, small businesses and labour-intensive industries. |
| A6 | Grid extension to new peri-urban areas, not just feeding the existing grid. |
| A7 | Rural or off-grid solutions (mini-grids, solar home systems, stand-alone solar). |

## How it is applied

- **Checked projects (verification register).** The reviewer reads the project's own documents (development objective, appraisal report, component costs) and records the criteria met in `access_criteria`, for example `A1;A7`. `access_pct` is the share of the money going to components that meet a criterion. Where the documents give component costs, those are used. For World Bank projects without a component split, the Bank's own "Access to Energy" theme share is used, but only once the criteria are met. `none` means no criterion is met (access share 0). `recheck` means the access share was set before these criteria were adopted on 7 Dec 2026 and is due for review.
- **Unchecked projects (automatic screen).** A title screen looks for the same ideas (access, electrification, off-grid, mini-grid, last mile, rural, peri-urban, solar home, cooking, productive use, clinics, schools). Money counts as access only when the title matches. This is a first pass and is replaced once the project is checked.
- Grid reinforcement, transmission lines and large generation count as access only where the documents tie them to one of the criteria, for example a line built to connect new rural customers.

The figures are ACCESS's estimates and are labelled as such on the dashboard.
