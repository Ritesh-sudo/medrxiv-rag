# Failed answers (20/105)

Each failure includes the retrieved excerpts and a diagnosis of which stage broke.

### q02 · single · Declined an answerable question

**Question:** How many additional tuberculosis episodes and deaths in 2021 were attributed to COVID-19 disruptions to case detection in Viet Nam?

**Expected:** The modelling estimated about 2,000 additional TB episodes and 1,100 additional TB deaths in 2021 due to COVID-19-related disruption of case detection.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. IMPACT OF CASE DETECTION AND COVID-19-RELATED DISRUPTIONS ON TUBERCULOSIS IN VIETNAM: A MODELLING ANALYSIS (doi:10.1101/2025.02.27.25323053), rerank 1.000 **(gold)**
2. IMPACT OF CASE DETECTION AND COVID-19-RELATED DISRUPTIONS ON TUBERCULOSIS IN VIETNAM: A MODELLING ANALYSIS (doi:10.1101/2025.02.27.25323053), rerank 0.995 **(gold)**
3. Excess mortality in England and Scotland in 2022: The long shadow of austerity and the return to an unacceptable pre-pandemic baseline (doi:10.1101/2025.03.03.25323230), rerank 0.970
4. Optimising COVID-19 Episode Identification Using Serology and PCR/Rapid Antigen Testing: Insights from the BRACE Trial (doi:10.1101/2025.03.12.25323795), rerank 0.919
5. Deaths averted by vaccination due to reduced transmission can exceed those from direct protection of vaccinated individuals for SARS-CoV-2 (doi:10.1101/2021.10.25.21265500), rerank 0.607

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q09 · single · Declined an answerable question

**Question:** What risk ratio for endometriosis was associated with Lyme disease in electronic health record data?

**Expected:** Lyme disease was associated with a risk ratio of 1.93 for endometriosis; other risk ratios were 1.5 for menorrhagia, 1.62 for miscarriage and 1.42 for fibroids.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.943.*

<details><summary>Retrieved excerpts</summary>

1. Lyme disease increases risk for multiple gynecological conditions (doi:10.1101/2025.03.03.25323258), rerank 0.943 **(gold)**
2. Discrepancies in widely used serological methods to detect Borrelia infections may cause missed Lyme diagnoses (doi:10.1101/2025.03.24.25323417), rerank 0.125
3. Lyme disease increases risk for multiple gynecological conditions (doi:10.1101/2025.03.03.25323258), rerank 0.011 **(gold)**
4. The 2025 Los Angeles Wildfires and Outpatient Acute Healthcare Utilization (doi:10.1101/2025.03.13.25323617), rerank 0.007
5. Discrepancies in widely used serological methods to detect Borrelia infections may cause missed Lyme diagnoses (doi:10.1101/2025.03.24.25323417), rerank 0.007

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q11 · single · Declined an answerable question

**Question:** How much did pneumococcal serotype 38 increase among invasive disease cases in young children in Germany and Poland?

**Expected:** Among children aged 0–4, serotype 38 rose from 4.3% to 17.1% of invasive pneumococcal disease in Germany and from 4.0% to 15.8% in Poland, with no comparable rise in the Netherlands.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.998.*

<details><summary>Retrieved excerpts</summary>

1. Streptococcus pneumoniae serotype 38 emerges as one of the dominant serotypes causing invasive pneumococcal disease in Germany and Poland, but not in the Netherlands (doi:10.1101/2025.03.04.25323220), rerank 0.998 **(gold)**
2. Streptococcus pneumoniae serotype 38 emerges as one of the dominant serotypes causing invasive pneumococcal disease in Germany and Poland, but not in the Netherlands (doi:10.1101/2025.03.04.25323220), rerank 0.881 **(gold)**
3. The Impact of COVID-19 Non-Pharmaceutical Interventions on Notifiable Infectious Diseases in Poland: A Comprehensive Analysis from 2014-2022 (doi:10.1101/2025.03.05.25323398), rerank 0.042
4. Serotype-specific pneumococcal invasiveness: a global meta-analysis of paired estimates of disease incidence and carriage prevalence (doi:10.1101/2025.03.03.25323223), rerank 0.008
5. The Impact of COVID-19 Non-Pharmaceutical Interventions on Notifiable Infectious Diseases in Poland: A Comprehensive Analysis from 2014-2022 (doi:10.1101/2025.03.05.25323398), rerank 0.005

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q13 · single · Answer contains numbers not found in the cited excerpts

**Question:** In the Finnish Twin Cohort, how was each additional stressful life event associated with breast cancer risk?

**Expected:** Each additional stressful life event was associated with a hazard ratio of 1.05 (95% CI 1.02–1.08) for breast cancer, among 10,342 women followed for 36 years with 719 cases.

**Pipeline answer:** Each additional stressful life event was associated with a 5% increased risk of breast cancer, with a hazard ratio of 1.05 per event (95% CI 1.02-1.08) [1].

**Citations:**
- [1] Long-Term Impact of Stressful Life Events on Breast Cancer Risk: A 36-Year Genetically Informed Prospective Study in the Finnish Twin Cohort, doi:[10.1101/2024.08.27.24312571](https://doi.org/10.1101/2024.08.27.24312571) (gold)

**Ungrounded numbers** (not in any cited excerpt): 5

**Scores:** key-number recall 1.00

<details><summary>Retrieved excerpts</summary>

1. Long-Term Impact of Stressful Life Events on Breast Cancer Risk: A 36-Year Genetically Informed Prospective Study in the Finnish Twin Cohort (doi:10.1101/2024.08.27.24312571), rerank 0.998 **(gold)**
2. Long-Term Impact of Stressful Life Events on Breast Cancer Risk: A 36-Year Genetically Informed Prospective Study in the Finnish Twin Cohort (doi:10.1101/2024.08.27.24312571), rerank 0.997 **(gold)**
3. Associations of Smoking Status and Leisure-time Physical Activity with Waist Circumference Change: Ten-year Follow-up among Twin Adults (doi:10.1101/2024.09.26.24314418), rerank 0.049
4. Midlife and old-age cardiovascular risk factors, educational attainment, and cognition at 90-years - population-based study with 48-years of follow-up (doi:10.1101/2025.03.04.25323082), rerank 0.033
5. Heterogenous associations of polygenic indices of 35 traits with mortality (doi:10.1101/2025.03.14.25323952), rerank 0.004

</details>

**Diagnosis:** The answer states numbers that appear in none of the excerpts it cites: an invented figure, a calculation, or a number borrowed from an uncited excerpt. In medical text each of these is unsafe to pass on unverified. Gold paper retrieved: **yes**.

### q20 · single · Missing key facts from the reference

**Question:** What was the pooled odds ratio of early-term birth after three consecutive heat-wave days in the eight-state US study?

**Expected:** Three consecutive heat-wave days were associated with a pooled odds ratio of 1.018 (95% CI 1.011–1.026) for early-term birth.

**Pipeline answer:** The pooled odds ratio of early-term birth after three consecutive heat-wave days in the eight-state US study was 1.015 [1].

**Citations:**
- [1] Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID), doi:[10.1101/2025.03.04.25323373](https://doi.org/10.1101/2025.03.04.25323373) (gold)

**Scores:** key-number recall 0.00

<details><summary>Retrieved excerpts</summary>

1. Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID) (doi:10.1101/2025.03.04.25323373), rerank 1.000 **(gold)**
2. Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID) (doi:10.1101/2025.03.04.25323373), rerank 0.995 **(gold)**
3. Loneliness in adults with cardiovascular disease and their social and emotional support needs: Implications for Hispanic adults from the 2023 Behavioral Risk Factor Surveillance System (doi:10.1101/2025.03.19.25324276), rerank 0.008
4. Characterizing antimicrobial selection pressure on resistance across four major causes of infections: Insights from the US Veterans Affairs Healthcare System, 2007-2021 (doi:10.1101/2025.03.12.25323875), rerank 0.000
5. Variant connective tissue as a risk factor for Long COVID: a case-control study (doi:10.1101/2025.02.27.25323047), rerank 0.000

</details>

**Diagnosis:** The answer omits or alters numbers that appear in the reference answer. Gold paper retrieved: **yes**.

### q23 · single · Declined an answerable question

**Question:** How was high cardiorespiratory fitness associated with becoming amyloid-beta positive in people who were amyloid-negative at baseline?

**Expected:** High cardiorespiratory fitness was associated with a hazard ratio of 0.42 (95% CI 0.20–0.88) for becoming amyloid-beta positive, in 533 participants followed for a mean of 6.0 years.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.987.*

<details><summary>Retrieved excerpts</summary>

1. The impact of cardiorespiratory fitness on Alzheimer's disease biomarkers and their relationships with cognitive decline. (doi:10.1101/2025.03.03.25323245), rerank 0.987 **(gold)**
2. The impact of cardiorespiratory fitness on Alzheimer's disease biomarkers and their relationships with cognitive decline. (doi:10.1101/2025.03.03.25323245), rerank 0.736 **(gold)**
3. Associations of Smoking Status and Leisure-time Physical Activity with Waist Circumference Change: Ten-year Follow-up among Twin Adults (doi:10.1101/2024.09.26.24314418), rerank 0.003
4. Associations of Perceived Neighborhood Factors and Alzheimer's Disease Polygenic Score with Cognition: Evidence from the Health and Retirement Study (doi:10.1101/2025.03.14.25324002), rerank 0.002
5. Proteomics signature of physical activity and risk of multimorbidity of cancer and cardiometabolic diseases (doi:10.1101/2025.03.26.25324689), rerank 0.001

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q25 · single · Declined an answerable question

**Question:** Roughly how many excess deaths occurred in England and Scotland relative to pre-austerity mortality trends?

**Expected:** The analysis estimated about 879,430 excess deaths relative to pre-austerity trends.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Excess mortality in England and Scotland in 2022: The long shadow of austerity and the return to an unacceptable pre-pandemic baseline (doi:10.1101/2025.03.03.25323230), rerank 1.000 **(gold)**
2. Excess mortality in England and Scotland in 2022: The long shadow of austerity and the return to an unacceptable pre-pandemic baseline (doi:10.1101/2025.03.03.25323230), rerank 1.000 **(gold)**
3. Excess respiratory, circulatory, neoplasm and other mortality rates during the Covid-19 pandemic in the EU and their implications (doi:10.1101/2025.03.07.25322542), rerank 0.004
4. The 2025 Los Angeles Wildfires and Outpatient Acute Healthcare Utilization (doi:10.1101/2025.03.13.25323617), rerank 0.003
5. Heterogenous associations of polygenic indices of 35 traits with mortality (doi:10.1101/2025.03.14.25323952), rerank 0.003

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q39 · single · Declined an answerable question

**Question:** How many US hospitalizations did influenza vaccination prevent in the 2022-2023 season, and what share came from reduced susceptibility and onward transmission?

**Expected:** Vaccination prevented an estimated 67,931 hospitalizations nationally in 2022-2023, and 61% of averted hospitalizations were attributed to reduced susceptibility and onward transmission.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Estimated Impact of 2022-2023 Influenza Vaccines on Annual Hospital Burden in the United States (doi:10.1101/2025.03.14.25323919), rerank 1.000 **(gold)**
2. Estimated Impact of 2022-2023 Influenza Vaccines on Annual Hospital Burden in the United States (doi:10.1101/2025.03.14.25323919), rerank 1.000 **(gold)**
3. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.054
4. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.034
5. Population Immunity to Hemagglutinin Head, Stalk and Neuraminidase of Highly Pathogenic Avian Influenza 2.3.4.4b A(H5N1) viruses in the United States and the Impact of Seasonal Influenza on A(H5N1) Immunity (doi:10.1101/2025.03.30.25323419), rerank 0.022

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q42 · single · Declined an answerable question

**Question:** What usability score did the Truenat TB test receive from professional users in Mozambique and Tanzania?

**Expected:** Truenat received a median System Usability Scale score of 90 out of 100.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. User perspectives on the Molbio Truenat platform and Tuberculosis assays for decentralized testing in Mozambique and Tanzania (doi:10.1101/2025.03.16.25324071), rerank 1.000 **(gold)**
2. User perspectives on the Molbio Truenat platform and Tuberculosis assays for decentralized testing in Mozambique and Tanzania (doi:10.1101/2025.03.16.25324071), rerank 0.826 **(gold)**
3. Uptake and feasibility of task-shifting of Xpert MTB/RIF Ultra testing from laboratory technicians to nurses to increase access and reduce time to results: a multi-country mixed method research (doi:10.1101/2025.03.24.25324527), rerank 0.001
4. Tuberculosis disease severity assessment using clinical variables and radiology enabled by artificial intelligence. (doi:10.1101/2024.08.19.24311411), rerank 0.001
5. Seasonal variation and interspecies dynamics among Plasmodium falciparum and ovale species in Bagamoyo, Tanzania (doi:10.1101/2025.03.12.25323778), rerank 0.000

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q43 · single · Declined an answerable question

**Question:** How many macrolide-resistant Bordetella pertussis cases were identified in France in 2024?

**Expected:** 14 macrolide-resistant cases were identified between February and November 2024, compared against 1,571 susceptible isolates.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Emergence of macrolide-resistant Bordetella pertussis in France, 2024: out of China (doi:10.1101/2025.03.15.25324024), rerank 1.000 **(gold)**
2. Emergence of macrolide-resistant Bordetella pertussis in France, 2024: out of China (doi:10.1101/2025.03.15.25324024), rerank 0.996 **(gold)**
3. How re-infections and newborns can change the visible and hidden epidemic dynamics? (doi:10.1101/2025.03.20.25324314), rerank 0.085
4. Combining demographic shifts with age-based resistance prevalence: a modelling estimate of future AMR burden in Europe and implications for targets (doi:10.1101/2025.03.20.25324297), rerank 0.033
5. Retrospective Wastewater Based Tracking of Measles Outbreak in Canton of Vaud, Switzerland: January - March 2024 (doi:10.1101/2025.03.11.25322836), rerank 0.008

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q47 · single · Declined an answerable question

**Question:** What was the odds ratio for a successful drug-resistant TB treatment outcome during COVID-19 in Sierra Leone?

**Expected:** The odds of a successful outcome during COVID-19 were lower, with an OR of 0.58 (95% CI 0.42 to 0.82); treatment completion fell from 74.7% before COVID to 63.3% during COVID.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Effect of the COVID-19 pandemic on drug-resistant tuberculosis treatment outcomes at a national referral hospital in Sierra Leone, 2017 to 2022: a retrospective study (doi:10.1101/2025.03.17.25324153), rerank 1.000 **(gold)**
2. Effect of the COVID-19 pandemic on drug-resistant tuberculosis treatment outcomes at a national referral hospital in Sierra Leone, 2017 to 2022: a retrospective study (doi:10.1101/2025.03.17.25324153), rerank 1.000 **(gold)**
3. Ocular Antibiotic Use in Young Danish Children from 2016 to 2023 (doi:10.1101/2025.02.26.25322849), rerank 0.668
4. Tuberculosis disease severity assessment using clinical variables and radiology enabled by artificial intelligence. (doi:10.1101/2024.08.19.24311411), rerank 0.541
5. IMPACT OF CASE DETECTION AND COVID-19-RELATED DISRUPTIONS ON TUBERCULOSIS IN VIETNAM: A MODELLING ANALYSIS (doi:10.1101/2025.02.27.25323053), rerank 0.455

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q65 · subgroup · Declined an answerable question

**Question:** What was the pooled odds ratio for preterm (not early-term) birth after three consecutive heat-wave days?

**Expected:** For preterm birth, three consecutive heat-wave days gave an odds ratio of 1.015 (95% CI 1.001-1.029).

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.999.*

<details><summary>Retrieved excerpts</summary>

1. Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID) (doi:10.1101/2025.03.04.25323373), rerank 0.999 **(gold)**
2. Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID) (doi:10.1101/2025.03.04.25323373), rerank 0.896 **(gold)**
3. Loneliness in adults with cardiovascular disease and their social and emotional support needs: Implications for Hispanic adults from the 2023 Behavioral Risk Factor Surveillance System (doi:10.1101/2025.03.19.25324276), rerank 0.012
4. Dihydroartemisinin-piperaquine plus sulfadoxine-pyrimethamine versus either drug alone for intermittent preventive treatment of malaria in pregnancy: a double-blind, randomized, controlled trial (doi:10.1101/2025.03.24.25324508), rerank 0.005
5. Episiotomy Practices and Associated Factors in Central Vietnam (doi:10.1101/2025.03.02.25323179), rerank 0.003

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q66 · subgroup · Declined an answerable question

**Question:** After pneumococcal conjugate vaccine introduction, what were the under-5 case-carrier ratios for non-vaccine serotypes in lower- versus higher-income countries?

**Expected:** After PCV introduction the under-5 case-carrier ratio for non-vaccine serotypes was 154 in low and lower-middle income countries versus 19 in upper-middle and high income countries.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.998.*

<details><summary>Retrieved excerpts</summary>

1. Serotype-specific pneumococcal invasiveness: a global meta-analysis of paired estimates of disease incidence and carriage prevalence (doi:10.1101/2025.03.03.25323223), rerank 0.998 **(gold)**
2. Serotype-specific pneumococcal invasiveness: a global meta-analysis of paired estimates of disease incidence and carriage prevalence (doi:10.1101/2025.03.03.25323223), rerank 0.994 **(gold)**
3. Serotype-specific pneumococcal invasiveness: a global meta-analysis of paired estimates of disease incidence and carriage prevalence (doi:10.1101/2025.03.03.25323223), rerank 0.449 **(gold)**
4. Pediatric antibiotic use associated with respiratory syncytial virus and influenza in the United States, 2008-2018 (doi:10.1101/2025.03.25.25324633), rerank 0.124
5. Streptococcus pneumoniae serotype 38 emerges as one of the dominant serotypes causing invasive pneumococcal disease in Germany and Poland, but not in the Netherlands (doi:10.1101/2025.03.04.25323220), rerank 0.117

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q67 · subgroup · Declined an answerable question

**Question:** How much did virtual respiratory visits rise among moderately exposed members after the 2025 Los Angeles wildfires?

**Expected:** Among moderately exposed members virtual respiratory visits were 34% higher (17%, 52%).

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.999.*

<details><summary>Retrieved excerpts</summary>

1. The 2025 Los Angeles Wildfires and Outpatient Acute Healthcare Utilization (doi:10.1101/2025.03.13.25323617), rerank 0.999 **(gold)**
2. The 2025 Los Angeles Wildfires and Outpatient Acute Healthcare Utilization (doi:10.1101/2025.03.13.25323617), rerank 0.998 **(gold)**
3. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.008
4. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.006
5. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.006

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q68 · subgroup · Declined an answerable question

**Question:** What was the rate of ocular antibiotic use among 1-year-old girls in Denmark in 2023?

**Expected:** Among 1-year-olds in 2023, use was 321 per 1,000 girls, compared with 386 per 1,000 boys.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Ocular Antibiotic Use in Young Danish Children from 2016 to 2023 (doi:10.1101/2025.02.26.25322849), rerank 1.000 **(gold)**
2. Combining demographic shifts with age-based resistance prevalence: a modelling estimate of future AMR burden in Europe and implications for targets (doi:10.1101/2025.03.20.25324297), rerank 0.011
3. Combining demographic shifts with age-based resistance prevalence: a modelling estimate of future AMR burden in Europe and implications for targets (doi:10.1101/2025.03.20.25324297), rerank 0.002
4. Emulating a Target Trial to Evaluate the Impact of Empiric Antimicrobial Strategies on Mortality in Enterococcal Bloodstream Infections (doi:10.1101/2025.03.24.25324203), rerank 0.002
5. Combining demographic shifts with age-based resistance prevalence: a modelling estimate of future AMR burden in Europe and implications for targets (doi:10.1101/2025.03.20.25324297), rerank 0.002

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q69 · direction · Declined an answerable question

**Question:** Did dietary plant diversity correlate with overall gut microbial diversity in young children?

**Expected:** No. Among 729 children aged 0-3, dietary plant diversity did not correlate with overall gut microbial diversity.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.999.*

<details><summary>Retrieved excerpts</summary>

1. Dietary plant diversity predicts early life microbiome maturation (doi:10.1101/2025.02.28.25323117), rerank 0.999 **(gold)**
2. The impact of different antimicrobial exposures on the gut microbiome in the ARMORD observational study (doi:10.1101/2024.03.06.24303874), rerank 0.012
3. The impact of different antimicrobial exposures on the gut microbiome in the ARMORD observational study (doi:10.1101/2024.03.06.24303874), rerank 0.008
4. Disruption in the Host-Phage Dynamics and Altered Microbial Diversity in the Upper Respiratory Tract of SARS-CoV-2 Infected Individuals (doi:10.1101/2025.03.25.25324602), rerank 0.000
5. Disruption in the Host-Phage Dynamics and Altered Microbial Diversity in the Upper Respiratory Tract of SARS-CoV-2 Infected Individuals (doi:10.1101/2025.03.25.25324602), rerank 0.000

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q70 · direction · Declined an answerable question

**Question:** Was the RSV vaccine effectiveness against any RSV infection in older adults in Michigan statistically significant?

**Expected:** No. Adjusted effectiveness was 50.8% but the 95% CI ran from -79.1% to 86.5%, crossing zero; only 14 of 281 adults were RSV-positive.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 1.000.*

<details><summary>Retrieved excerpts</summary>

1. Respiratory syncytial virus (RSV) vaccine effectiveness and antibody correlates of protection among older adults in the Community Vaccine Effectiveness (CoVE) observational study. (doi:10.1101/2025.03.14.25323981), rerank 1.000 **(gold)**
2. Respiratory syncytial virus (RSV) vaccine effectiveness and antibody correlates of protection among older adults in the Community Vaccine Effectiveness (CoVE) observational study. (doi:10.1101/2025.03.14.25323981), rerank 0.938 **(gold)**
3. Estimated Impact of 2022-2023 Influenza Vaccines on Annual Hospital Burden in the United States (doi:10.1101/2025.03.14.25323919), rerank 0.344
4. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.096
5. Monitoring Report: Respiratory Viruses - February 2025 Data (doi:10.1101/2024.11.21.24317745), rerank 0.039

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q71 · direction · Missing key facts from the reference

**Question:** Were IL-6 receptor inhibitors associated with higher or lower ward mortality in severe COVID-19 in the French study?

**Expected:** Higher: ward mortality was 18.7% with IL-6 receptor inhibitors versus 10.5% without.

**Pipeline answer:** Higher [1][2]

**Citations:**
- [1] Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19: a retrospective multicentric study, doi:[10.1101/2025.03.04.25323313](https://doi.org/10.1101/2025.03.04.25323313) (gold)
- [2] Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19: a retrospective multicentric study, doi:[10.1101/2025.03.04.25323313](https://doi.org/10.1101/2025.03.04.25323313) (gold)

**Scores:** key-number recall 0.00

<details><summary>Retrieved excerpts</summary>

1. Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19: a retrospective multicentric study (doi:10.1101/2025.03.04.25323313), rerank 1.000 **(gold)**
2. Benefit and risk associated with interleukin-6 receptor inhibitor administration during severe COVID-19: a retrospective multicentric study (doi:10.1101/2025.03.04.25323313), rerank 0.998 **(gold)**
3. An Allele of the MTHFR one-carbon metabolism gene predicts severity of COVID-19 (doi:10.1101/2025.02.28.25323089), rerank 0.922
4. Excess mortality in England and Scotland in 2022: The long shadow of austerity and the return to an unacceptable pre-pandemic baseline (doi:10.1101/2025.03.03.25323230), rerank 0.708
5. Evaluating biomedical feature fusion on machine learning's predictability and interpretability of COVID-19 severity types (doi:10.1101/2024.04.04.24305295), rerank 0.482

</details>

**Diagnosis:** The answer omits or alters numbers that appear in the reference answer. Gold paper retrieved: **yes**.

### q73 · sample_size · Declined an answerable question

**Question:** How many children were included in the fine-scale urban malaria mapping study in Greater Accra?

**Expected:** The study included 12,371 children aged 6 months to 10 years, with predicted prevalence ranging from 0 to 52%.

**Pipeline answer:** I can't answer that from the indexed medRxiv reports. None of the retrieved excerpts contain the information needed.

*Declined via `llm_abstained`; top re-ranker score 0.994.*

<details><summary>Retrieved excerpts</summary>

1. Fine scale spatial mapping of urban malaria prevalence for microstratification in an urban area of Ghana (doi:10.1101/2025.03.03.25322260), rerank 0.994 **(gold)**
2. Fine scale spatial mapping of urban malaria prevalence for microstratification in an urban area of Ghana (doi:10.1101/2025.03.03.25322260), rerank 0.029 **(gold)**
3. Preterm and early-term delivery after heat waves in eight US states: A case-crossover study using the High-resolution Urban Meteorology for Impacts Dataset (HUMID) (doi:10.1101/2025.03.04.25323373), rerank 0.002
4. Estimating the potential malaria morbidity and mortality avertable by the President's Malaria Initiative in 2025: a geospatial modelling analysis (doi:10.1101/2025.02.28.25323072), rerank 0.001
5. A Probabilistic Synthesis of Malaria Epidemiology: Exposure, Infection, Parasite Densities, and Detection (doi:10.1101/2025.03.24.25324561), rerank 0.001

</details>

**Diagnosis:** Gate or model declined even though the gold paper is in the corpus. Check the retrieved sources: if the gold paper is absent, retrieval missed it; if present with a low re-ranker score, the gate threshold is too strict; if present and high, the LLM was over-cautious. Gold paper retrieved: **yes**.

### q77 · multi · Missing key facts from the reference

**Question:** What did the two Swedish cohort studies of lower urinary tract symptoms report about prevalence and heritability?

**Expected:** Using the narrow definition, prevalence was 0.5% for storage and 0.1% for voiding symptoms, and heritability was 55% for storage and 40% for voiding symptoms, in a cohort of 982,903 individuals.

**Pipeline answer:** The two Swedish cohort studies reported the following about prevalence and heritability of lower urinary tract symptoms (LUTS) in children and young adults:

- In the first study [1][3], familial aggregation was strong, with siblings of affected individuals having up to a 7.41-fold increased risk for storage LUTS and a 6.53-fold increased risk for voiding LUTS. Heritability estimates ranged from 26% to 55%, suggesting a substantial genetic contribution. Cousin recurrence risks were lower, supporting a genetic contribution to LUTS. Sex-specific analyses showed higher familial aggregation in same-sex sibling pairs, particularly for voiding LUTS in female-female pairs.

- In the second study [2][4], the prevalence of LUTS was underestimated when relying solely on ICD-10 diagnostic codes. Broader diagnostic criteria, including ICD-medication definitions, revealed higher prevalences. Notably, females were diagnosed at older ages. The study concluded that these findings underscore the necessity for more inclusive diagnostic approaches in epidemiological research to capture and understand the full scope of LUTS accurately.

**Citations:**
- [1] Familial Risk and Heritability of Lower Urinary Tract Symptoms in Children and Young Adults, doi:[10.1101/2025.03.15.25324031](https://doi.org/10.1101/2025.03.15.25324031) (gold)
- [3] Familial Risk and Heritability of Lower Urinary Tract Symptoms in Children and Young Adults, doi:[10.1101/2025.03.15.25324031](https://doi.org/10.1101/2025.03.15.25324031) (gold)
- [2] Age- and Sex-Specific Prevalence of Lower Urinary Tract Symptoms in Pediatric and Young Adults in a Swedish National Cohort, doi:[10.1101/2025.03.15.25324030](https://doi.org/10.1101/2025.03.15.25324030) (gold)
- [4] Age- and Sex-Specific Prevalence of Lower Urinary Tract Symptoms in Pediatric and Young Adults in a Swedish National Cohort, doi:[10.1101/2025.03.15.25324030](https://doi.org/10.1101/2025.03.15.25324030) (gold)

**Scores:** key-number recall 0.25

<details><summary>Retrieved excerpts</summary>

1. Familial Risk and Heritability of Lower Urinary Tract Symptoms in Children and Young Adults (doi:10.1101/2025.03.15.25324031), rerank 0.961 **(gold)**
2. Age- and Sex-Specific Prevalence of Lower Urinary Tract Symptoms in Pediatric and Young Adults in a Swedish National Cohort (doi:10.1101/2025.03.15.25324030), rerank 0.860 **(gold)**
3. Familial Risk and Heritability of Lower Urinary Tract Symptoms in Children and Young Adults (doi:10.1101/2025.03.15.25324031), rerank 0.800 **(gold)**
4. Age- and Sex-Specific Prevalence of Lower Urinary Tract Symptoms in Pediatric and Young Adults in a Swedish National Cohort (doi:10.1101/2025.03.15.25324030), rerank 0.765 **(gold)**
5. Familial Risk and Heritability of Lower Urinary Tract Symptoms in Children and Young Adults (doi:10.1101/2025.03.15.25324031), rerank 0.425 **(gold)**

</details>

**Diagnosis:** The answer omits or alters numbers that appear in the reference answer. Gold paper retrieved: **yes**.
