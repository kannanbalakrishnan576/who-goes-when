# Prompt: schedule the day (no solver)

You are the dispatcher for a heating and cooling service company. Write the
schedule for Monday 9 November 2026. Reason it out and reply with the plan only.

## Rules (every one must hold)

1. Each job is done at most once.
2. Skills: a technician can only do a job whose `skill` is in their `skills`.
   Jobs with skill `general` can go to anyone.
3. Windows: the technician must ARRIVE (start the job) between `window_open`
   and `window_close`.
4. One job at a time per technician, with driving time between jobs
   (see travel minutes between zones).
5. Shifts: each technician leaves home (their `home_zone`) no earlier than
   08:00 and must be back home by 18:00 at the latest (17:00 plus up to 60
   minutes of overtime). Count the drive from home to the first job and from
   the last job back home.
6. Parts: if the job's `likely_part` is NOT in that technician's van stock,
   the visit takes 35 minutes longer (a depot stop), so end = start +
   duration_min + 35.

## Goal

Do all urgent jobs (priority 3), then as many other jobs as possible
(priority 2 before 1). Then keep driving and overtime low. If a job can't be
fitted, leave it out.

## Output

Reply with a CSV only, no commentary, with this header:

    tech_id,job_id,start,end

Times as HH:MM, 24-hour.

## Data

### technicians.csv
```
tech_id,skills,home_zone,shift_start,shift_end,max_overtime_min
T-201,gas;electrical,North,08:00,17:00,60
T-205,gas,East,08:00,17:00,60
T-212,refrigerant,West,08:00,17:00,60
T-218,refrigerant;electrical,South,08:00,17:00,60
T-221,gas;refrigerant,Central,08:00,17:00,60
T-233,electrical,North,08:00,17:00,60
T-240,gas,South,08:00,17:00,60
T-247,refrigerant;gas,West,08:00,17:00,60
```

### van_stock.csv
```
tech_id,part_id
T-201,BM-1/2HP
T-201,CAP-10
T-201,CB-50A
T-201,CP-120
T-201,FLT-SW
T-201,FS-01
T-201,IGN-HSI
T-205,CB-50A
T-205,CP-120
T-205,FLT-SW
T-205,FS-01
T-205,IGN-HSI
T-212,CAP-45-5
T-212,CP-120
T-212,FLT-SW
T-212,FM-1/4HP
T-212,HSK-01
T-218,BM-1/2HP
T-218,CAP-10
T-218,CAP-45-5
T-218,CB-50A
T-218,CP-120
T-218,FLT-SW
T-218,FM-1/4HP
T-218,HSK-01
T-221,CAP-45-5
T-221,CB-50A
T-221,CP-120
T-221,FLT-SW
T-221,FM-1/4HP
T-221,FS-01
T-221,HSK-01
T-221,IGN-HSI
T-233,BM-1/2HP
T-233,CAP-10
T-233,CB-50A
T-233,CP-120
T-233,FLT-SW
T-240,CB-50A
T-240,CP-120
T-240,FLT-SW
T-240,FS-01
T-240,IGN-HSI
T-247,CAP-45-5
T-247,CB-50A
T-247,CP-120
T-247,FLT-SW
T-247,FM-1/4HP
T-247,FS-01
T-247,HSK-01
T-247,IGN-HSI
```

### jobs.csv
```
job_id,problem_code,problem,skill,zone,duration_min,window,window_open,window_close,priority,likely_part
J01,P03,Blower not running,electrical,South,90,AM,08:00,12:00,2,CB-50A
J02,P01,No cooling,refrigerant,North,120,AM,08:00,12:00,2,CAP-45-5
J03,P02,No heat,gas,South,75,PM,12:00,17:00,3,IND-MTR
J04,P02,No heat,gas,North,75,Any,08:00,16:00,3,CB-50A
J05,P04,Water at indoor unit,general,South,45,AM,08:00,12:00,2,FLT-SW
J06,P04,Water at indoor unit,general,East,45,PM,12:00,17:00,2,CP-120
J07,P02,No heat,gas,West,105,PM,12:00,17:00,3,CB-50A
J08,P04,Water at indoor unit,general,East,75,AM,08:00,12:00,2,CP-120
J09,P03,Blower not running,electrical,West,45,PM,12:00,17:00,2,CB-50A
J10,P02,No heat,gas,West,60,AM,08:00,12:00,3,FS-01
J11,P02,No heat,gas,North,75,AM,08:00,12:00,3,CB-50A
J12,P01,No cooling,refrigerant,West,120,PM,12:00,17:00,2,CAP-45-5
J13,P02,No heat,gas,Central,90,PM,12:00,17:00,2,IGN-HSI
J14,P02,No heat,gas,West,90,AM,08:00,12:00,3,IGN-HSI
J15,P03,Blower not running,electrical,West,75,PM,12:00,17:00,2,CAP-10
J16,P01,No cooling,refrigerant,North,90,Any,08:00,16:00,2,CAP-45-5
J17,P03,Blower not running,electrical,East,45,AM,08:00,12:00,2,BM-1/2HP
J18,P04,Water at indoor unit,general,North,45,PM,12:00,17:00,1,FLT-SW
J19,P04,Water at indoor unit,general,Central,75,PM,12:00,17:00,2,CP-120
J20,P03,Blower not running,electrical,East,45,AM,08:00,12:00,2,BM-1/2HP
J21,P04,Water at indoor unit,general,East,75,AM,08:00,12:00,2,EVAP-PAN
J22,P01,No cooling,refrigerant,West,90,AM,08:00,12:00,1,HSK-01
J23,P01,No cooling,refrigerant,South,90,AM,08:00,12:00,1,CAP-45-5
J24,P03,Blower not running,electrical,Central,75,AM,08:00,12:00,2,CAP-10
J25,P04,Water at indoor unit,general,Central,75,Any,08:00,16:00,1,DRN-KIT
J26,P02,No heat,gas,Central,90,AM,08:00,12:00,2,IGN-HSI
J27,P02,No heat,gas,Central,60,AM,08:00,12:00,3,IGN-HSI
J28,P03,Blower not running,electrical,North,90,AM,08:00,12:00,2,BM-1/2HP
J29,P02,No heat,gas,West,60,AM,08:00,12:00,2,CB-50A
J30,P02,No heat,gas,North,75,AM,08:00,12:00,3,CB-50A
J31,P04,Water at indoor unit,general,North,75,AM,08:00,12:00,1,CP-120
J32,P02,No heat,gas,Central,60,AM,08:00,12:00,3,FS-01
J33,P01,No cooling,refrigerant,East,120,Any,08:00,16:00,2,R410-25
J34,P02,No heat,gas,Central,90,AM,08:00,12:00,3,IGN-HSI
J35,P01,No cooling,refrigerant,Central,90,Any,08:00,16:00,2,FM-1/4HP
J36,P01,No cooling,refrigerant,Central,90,AM,08:00,12:00,2,CAP-45-5
J37,P04,Water at indoor unit,general,Central,45,AM,08:00,12:00,2,CP-120
J38,P03,Blower not running,electrical,East,60,Any,08:00,16:00,2,CB-50A
J39,P03,Blower not running,electrical,West,45,Any,08:00,16:00,1,BM-1/2HP
J40,P01,No cooling,refrigerant,South,90,Any,08:00,16:00,1,CAP-45-5
```

### travel_minutes.csv
```
from_zone,to_zone,minutes
North,North,12
North,South,42
North,East,33
North,West,33
North,Central,26
South,North,42
South,South,12
South,East,33
South,West,33
South,Central,26
East,North,33
East,South,33
East,East,12
East,West,42
East,Central,26
West,North,33
West,South,33
West,East,42
West,West,12
West,Central,26
Central,North,26
Central,South,26
Central,East,26
Central,West,26
Central,Central,12
```
