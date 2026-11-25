# PHASE 4: SPORTS DATA METRIC STANDARDIZATION SPECIFICATION

**Document ID:** `PHASE_4_SPORTS_METRIC_STANDARDIZATION`  
**Version:** 1.0.0  
**Author:** Sports Analytics Researcher & Database Architect  
**Status:** Canonical Standard  

---

## 1. Overview & Principles

To guarantee cross-sport comparability, scientific accuracy, and reliable machine learning feature extraction, all physical measurements, biometric markers, and performance test scores ingested or calculated within the Athlete Management platform must adhere to the standardized nomenclature, units, bounds, and protocols defined herein.

### Core Principles:
1. **SI Unit Preference:** Standardize on seconds ($s$), meters/centimeters ($cm$), kilograms ($kg$), kilometers per hour ($km/h$), and milliliters per kg per minute ($mL/kg/min$).
2. **Polarity Flag (`higher_is_better`):** Explicitly indicates whether a higher numerical value signifies superior athletic performance (e.g., jump height, sprint speed) or if a lower value is superior (e.g., elapsed sprint time, hurdle time, race time).
3. **Plausibility Bounds:** Hard physiological limits $[V_{\min}, V_{\max}]$ outside of which measurements are flagged as corrupted or invalid and rejected by ingestion validation pipelines.

---

## 2. Standardized Metric Catalog

| Metric Code | Canonical Name | Category | Standard Unit | Allowed Range | Precision | Polarity (`higher_is_better`) | Applicable Sports | Measurement Protocol Description |
|---|---|---|---|---|---|---|---|---|
| `SPRINT_40YD` | 40-Yard Dash | Speed | seconds ($s$) | $[4.00, 10.00]$ | 2 decimals | **False** (Lower is better) | Football, Track, Rugby, Baseball | Fully Automatic Timing (FAT) or dual-beam electronic laser gates from a stationary 3-point or 2-point stance. |
| `SPRINT_100M` | 100-Meter Sprint | Speed | seconds ($s$) | $[9.50, 25.00]$ | 2 decimals | **False** (Lower is better) | Athletics, Track & Field | IAAF/World Athletics certified electronic starting blocks and finish photo-finish cameras. |
| `SPRINT_60M` | 60-Meter Sprint | Speed | seconds ($s$) | $[6.00, 15.00]$ | 2 decimals | **False** (Lower is better) | Athletics, Indoor Track | Standard indoor electronic timing gate from starting blocks. |
| `SPRINT_VELOCITY_MAX` | Maximum Sprint Velocity | Speed | $m/s$ | $[5.00, 13.00]$ | 2 decimals | **True** (Higher is better) | Football, Soccer, Athletics, Rugby | Peak speed captured via 10Hz/20Hz GPS tracker or 30m–40m radar/laser gun trap. |
| `VERTICAL_JUMP` | Countermovement Vertical Jump | Power | centimeters ($cm$) | $[25.0, 130.0]$ | 1 decimal | **True** (Higher is better) | Basketball, Football, Volleyball, Track | Contact switch mat, dual triaxial force plates, or Vertec jump vane system without preliminary step. |
| `BROAD_JUMP` | Standing Broad Jump | Power | centimeters ($cm$) | $[120.0, 380.0]$ | 1 decimal | **True** (Higher is better) | Football, Track, Basketball | Standard 2-foot takeoff from line onto calibrated landing mat; measured at trailing heel. |
| `AGILITY_SHUTTLE_5_10_5`| 20-Yard Pro Agility Shuttle | Agility | seconds ($s$) | $[3.60, 7.50]$ | 2 decimals | **False** (Lower is better) | Football, Basketball, Tennis, Soccer | 3-cone 5-10-5 yard lateral change-of-direction shuttle on flat turf with electronic timing gate. |
| `AGILITY_L_DRILL` | 3-Cone L-Drill | Agility | seconds ($s$) | $[6.20, 11.00]$ | 2 decimals | **False** (Lower is better) | Football, Rugby, Lacrosse | Standard 3-cone L pattern testing lateral change of direction and deceleration. |
| `VO2_MAX` | Maximal Oxygen Uptake | Endurance | $mL/kg/min$ | $[25.0, 95.0]$ | 1 decimal | **True** (Higher is better) | Soccer, Distance Running, Cycling, Swimming | Open-circuit spirometry metabolic cart during graded treadmill or cycle ergometer Bruce/ramp protocol. |
| `YOYO_IR1` | Yo-Yo Intermittent Recovery Level 1 | Endurance | meters ($m$) | $[200, 3600]$ | Integer | **True** (Higher is better) | Soccer, Basketball, Field Hockey | 20m shuttle run with progressive acoustic beeps and 10s active recovery interval until failure. |
| `BENCH_PRESS_1RM` | Bench Press One-Rep Max | Strength | kilograms ($kg$) | $[30.0, 320.0]$ | 1 decimal | **True** (Higher is better) | Football, Rugby, Strength Athletics | Standard Olympic barbell 1RM or repetition-maximum calculation based on NSCA standards. |
| `BENCH_PRESS_225_REPS`| Bench Press 225-lb Repetitions | Strength | repetitions | $[0, 55]$ | Integer | **True** (Higher is better) | American Football | Total repetitions of 225 lbs ($102.15\text{ kg}$) performed to full chest contact and lockout. |
| `SWIM_100M_FREE` | 100-Meter Freestyle Swim | Speed / Endurance | seconds ($s$) | $[45.00, 150.00]$ | 2 decimals | **False** (Lower is better) | Swimming | FINA standard 50m long-course pool electronic touch pad timing. |
| `TENNIS_SERVE_SPEED` | Tennis First Serve Velocity | Speed / Power | $km/h$ | $[100.0, 260.0]$ | 1 decimal | **True** (Higher is better) | Tennis | Calibrated continuous-wave Doppler radar gun placed behind baseline on court axis. |
| `ACWR_7_28` | Acute:Chronic Workload Ratio | Workload | ratio | $[0.20, 3.00]$ | 2 decimals | Context-dependent ($[0.8, 1.3]$ optimal) | All sports | Coupled or uncoupled rolling 7-day average workload divided by 28-day rolling average workload. |

---

## 3. Unit Conversion & Ingestion Normalization Rules

1. **Imperial to SI Distance/Length:**
   - Yards to meters: $d_{\text{meters}} = d_{\text{yards}} \times 0.9144$
   - Inches to centimeters: $d_{\text{cm}} = d_{\text{inches}} \times 2.54$
   - Feet to centimeters: $d_{\text{cm}} = d_{\text{feet}} \times 30.48$
2. **Imperial to SI Weight/Mass:**
   - Pounds to kilograms: $m_{\text{kg}} = m_{\text{lbs}} \times 0.45359237$
3. **Speed Conversions:**
   - Miles per hour to km/h: $v_{\text{km/h}} = v_{\text{mph}} \times 1.60934$
   - Miles per hour to m/s: $v_{\text{m/s}} = v_{\text{mph}} \times 0.44704$
4. **Time Formats:**
   - Minutes:Seconds (e.g. `1:42.50`) must be parsed to total elapsed seconds ($102.50\text{ s}$).
