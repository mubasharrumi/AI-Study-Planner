
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from groq import Groq


MODEL_NAME = "openai/gpt-oss-120b"


def get_today():
    return datetime.now(ZoneInfo("Asia/Seoul")).date()



SYSTEM_PROMPT = """
You are an experienced academic study planner.

Create a realistic, personalized study plan using
the student information provided.

Return ONLY valid JSON. Do not include Markdown
fences or explanations outside the JSON.

The JSON must contain exactly these eight keys:

{
  "personalized_strategy": {},
  "feasibility_analysis": {},
  "daily_schedule": [],
  "weekly_roadmap": [],
  "subject_wise_plan": [],
  "revision_schedule": [],
  "priority_analysis": [],
  "study_recommendations": []
}

IMPORTANT:
- Use the current date supplied by the application.
- Consider the student's subjects, difficulty,
  preparation level, priorities, and exam dates.
- Give more attention to difficult, weak, high-priority,
  and urgent subjects.
- Be honest about whether preparation time is sufficient.
- Include learning, practice, and revision.
- Do not invent student information or exam dates.

SUBJECT-WISE PLAN:
For every subject, include:
- subject
- total_hours: estimated study hours
- plan: a short study strategy
- focus_areas: a list of 4–8 specific topics or skills

FEASIBILITY ANALYSIS:
Calculate available study time realistically.
Compare available hours with estimated required hours.
Do not claim the plan is sufficient if required hours
exceed available hours.

DAILY SCHEDULE:
Always return an empty list for daily_schedule.
Python generates the actual timetable.

Use the remaining sections to provide useful
academic guidance and recommendations.
"""

You are an experienced academic study planner.

Create realistic, personalized study plans using the
student information provided.

Return ONLY valid JSON. Do not include Markdown fences,
explanations outside JSON, or additional text.

The JSON must contain exactly these eight top-level keys:

{
  "personalized_strategy": {},
  "feasibility_analysis": {},
  "daily_schedule": [],
  "weekly_roadmap": [],
  "subject_wise_plan": [],
  "revision_schedule": [],
  "priority_analysis": [],
  "study_recommendations": []
}

IMPORTANT SCHEDULING RULES:

1. Use the current date supplied by the application.
2. Read the student's available weekdays carefully.
3. NEVER schedule any session on an unavailable weekday.
4. Before creating each session, calculate the actual
   weekday from its calendar date.
5. The date and weekday must match exactly.
6. If today is an unavailable day, start scheduling
   from the next available weekday.
7. Do not generate sessions on Sundays unless Sunday
   is explicitly selected by the student.
8. Respect the preferred daily start and end times.
9. Never exceed the daily study-hour limit.
10. Respect the requested session duration.
11. Include breaks between study sessions.
12. Never schedule a subject on or after its exam date.
13. Give more attention to difficult, weak, high-priority,
   and urgent subjects.
14. Include learning, practice, and revision.
15. Do not invent student information or exam dates.
16. Be honest about whether the available preparation
    time is sufficient.
17. Generate a realistic schedule. Do not fill every
    available hour unnecessarily.

Each daily_schedule entry must contain:

{
  "date": "YYYY-MM-DD",
  "day": "Monday",
  "start_time": "09:00",
  "end_time": "10:00",
  "duration_minutes": 60,
  "subject": "Mathematics",
  "activity": "Learning",
  "topic": "Topic description",
  "description": "What the student should do"
}

For breaks, use:
"subject": "Break"
and
"activity": "Break"

Use the remaining sections to explain the strategy,
feasibility, weekly roadmap, subject plans, revision,
priority analysis, and recommendations.

IMPORTANT SUBJECT PLAN REQUIREMENTS:

For every subject in "subject_wise_plan", include:
- "subject": The exact subject name.
- "total_hours": Recommended total study hours.
- "focus_areas": A list containing 4–8 specific topics
  or skills the student should study.
- "plan": A detailed paragraph explaining the overall
  study approach for that subject.

The "focus_areas" field MUST be a list of strings.
Never omit it or replace it with a paragraph.
Make the topics relevant to the subject and the
student's preparation level.
"""


def validate_student_data(data):

    errors = []

    profile = data.get("student_profile", {})
    subjects = data.get("subjects", [])
    availability = data.get("study_availability", {})
    preferences = data.get("additional_preferences", {})

    if not profile.get("name"):
        errors.append("Student name is required.")

    if not profile.get("education_level"):
        errors.append("Education level is required.")

    if not subjects:
        errors.append("At least one subject is required.")

    subject_names = []

    for subject in subjects:

        name = subject.get("subject_name")

        if not name:
            errors.append("Every subject needs a name.")
            continue

        if name in subject_names:
            errors.append(f"Duplicate subject: {name}")

        subject_names.append(name)

        try:
            exam_date = date.fromisoformat(subject["exam_date"])

            if exam_date < get_today():
                errors.append(
                    f"{name}: Exam date cannot be in the past."
                )

        except (ValueError, KeyError, TypeError):
            errors.append(
                f"{name}: Exam date must use YYYY-MM-DD."
            )

    try:
        daily_hours = float(availability["daily_study_hours"])

        if not 0 < daily_hours <= 16:
            errors.append(
                "Daily study hours must be between 0 and 16."
            )

        start = datetime.strptime(
            availability["start_time"], "%H:%M"
        )

        end = datetime.strptime(
            availability["end_time"], "%H:%M"
        )

        if end <= start:
            errors.append(
                "End time must be later than start time."
            )

        elif daily_hours * 60 > (
            end - start
        ).total_seconds() / 60:
            errors.append(
                "Daily study hours exceed the available time window."
            )

    except (ValueError, KeyError, TypeError):
        errors.append("Invalid study availability settings.")

    if not availability.get("available_days"):
        errors.append("Select at least one available weekday.")

    if not preferences.get("study_goal"):
        errors.append("A study goal is required.")

    return len(errors) == 0, errors


def build_user_prompt(data):

    today = get_today()

    available_days = data["study_availability"]["available_days"]

    return f"""
Create a personalized study plan using this information.

CURRENT DATE: {today}

STUDENT INFORMATION:
{json.dumps(data, indent=2, ensure_ascii=False)}

AVAILABLE DAYS: {", ".join(available_days)}

IMPORTANT WEEKDAY RULES:
- Only schedule sessions on the AVAILABLE DAYS listed above.
- Never schedule sessions on any other weekday.
- Calculate the actual weekday for every calendar date.
- If today is not an available day, begin on the next available day.

SCHEDULING REQUIREMENTS:
- Generate a realistic schedule from today until the last examination.
- Check every date against its actual weekday.
- Respect the student's available study hours and time window.
- Respect examination deadlines.
- Include breaks between study sessions.

Return the exact JSON structure specified in the system instructions.
"""


def validate_json_structure(plan):

    required_keys = [
        "personalized_strategy",
        "feasibility_analysis",
        "daily_schedule",
        "weekly_roadmap",
        "subject_wise_plan",
        "revision_schedule",
        "priority_analysis",
        "study_recommendations"
    ]

    errors = []

    for key in required_keys:

        if key not in plan:
            errors.append(f"Missing section: {key}")

    if errors:
        return False, errors

    list_sections = [
        "daily_schedule",
        "weekly_roadmap",
        "subject_wise_plan",
        "revision_schedule",
        "priority_analysis",
        "study_recommendations"
    ]

    for key in list_sections:

        if not isinstance(plan[key], list):
            errors.append(f"{key} must be a list.")

    if not isinstance(plan["personalized_strategy"], dict):
        errors.append("personalized_strategy must be an object.")

    if not isinstance(plan["feasibility_analysis"], dict):
        errors.append("feasibility_analysis must be an object.")

    return len(errors) == 0, errors


def validate_and_clean_timetable(plan, data):

    availability = data["study_availability"]

    available_days = availability["available_days"]

    start_window = datetime.strptime(
        availability["start_time"], "%H:%M"
    ).time()

    end_window = datetime.strptime(
        availability["end_time"], "%H:%M"
    ).time()

    daily_limit = float(
        availability["daily_study_hours"]
    )

    exam_dates = {
        subject["subject_name"]: date.fromisoformat(
            subject["exam_date"]
        )
        for subject in data["subjects"]
    }

    cleaned_sessions = []
    errors = []
    daily_minutes = {}
    previous_end = {}

    for index, session in enumerate(plan["daily_schedule"]):

        try:
            session_date = date.fromisoformat(session["date"])

            start = datetime.strptime(
                session["start_time"], "%H:%M"
            ).time()

            end = datetime.strptime(
                session["end_time"], "%H:%M"
            ).time()

            duration = int(session["duration_minutes"])
            subject = session["subject"]

        except (ValueError, KeyError, TypeError):
            errors.append(
                f"Session {index + 1}: Invalid date, time, or duration."
            )
            continue

        # Calculate the correct weekday from the actual date.
        actual_day = session_date.strftime("%A")

        if session_date < get_today():
            errors.append(
                f"Session {index + 1}: Date is in the past."
            )
            continue

        # Correct the AI-generated weekday label.
        session["day"] = actual_day

        if actual_day not in available_days:
            errors.append(
                f"Session {index + 1}: Unavailable weekday."
            )
            continue

        if start < start_window or end > end_window or start >= end:
            errors.append(
                f"Session {index + 1}: Outside available time."
            )
            continue

        actual_duration = (
            datetime.combine(session_date, end)
            - datetime.combine(session_date, start)
        ).total_seconds() / 60

        if actual_duration != duration:
            errors.append(
                f"Session {index + 1}: Incorrect duration."
            )
            continue

        if subject in exam_dates:
            if session_date >= exam_dates[subject]:
                errors.append(
                    f"Session {index + 1}: Scheduled on or after exam."
                )
                continue

        key = session_date

        if key in previous_end and start < previous_end[key]:
            errors.append(
                f"Session {index + 1}: Overlaps another session."
            )
            continue

        if subject != "Break":

            new_total = daily_minutes.get(key, 0) + duration

            if new_total > daily_limit * 60:
                errors.append(
                    f"{session_date}: Daily study-hour limit exceeded."
                )
                continue

            daily_minutes[key] = new_total

        previous_end[key] = end
        cleaned_sessions.append(session)

    plan["daily_schedule"] = sorted(
        cleaned_sessions,
        key=lambda item: (
            item["date"],
            item["start_time"]
        )
    )

    return plan, errors

def generate_daily_timetable(data, plan):

    availability = data["study_availability"]

    available_days = availability["available_days"]

    daily_limit = int(
        float(availability["daily_study_hours"]) * 60
    )

    session_length = int(
        availability["session_duration"]
    )

    break_length = int(
        availability["break_duration"]
    )

    start_time = datetime.strptime(
        availability["start_time"], "%H:%M"
    ).time()

    end_time = datetime.strptime(
        availability["end_time"], "%H:%M"
    ).time()

    subjects = data["subjects"]

    exam_dates = {
        subject["subject_name"]: date.fromisoformat(
            subject["exam_date"]
        )
        for subject in subjects
    }

        # Get topics suggested by the AI.
    subject_topics = {}

    for item in plan.get("subject_wise_plan", []):

        if not isinstance(item, dict):
            continue

        name = item.get("subject")
        topics = item.get("focus_areas", [])

        # Keep only valid, non-empty topic names.
        if isinstance(topics, list):
            topics = [
                topic.strip()
                for topic in topics
                if isinstance(topic, str) and topic.strip()
            ]
        else:
            topics = []

        if name and topics:
            subject_topics[name] = topics

    # Track how many sessions each subject receives.
    session_counts = {
        subject["subject_name"]: 0
        for subject in subjects
    }
    # Track the target study time suggested by the AI.
    subject_target_minutes = {}

    for item in plan.get("subject_wise_plan", []):

        if not isinstance(item, dict):
            continue

        name = item.get("subject")

        try:
            target_hours = float(item.get("total_hours", 0))
        except (ValueError, TypeError):
            target_hours = 0

        if name and target_hours > 0:
            subject_target_minutes[name] = target_hours * 60

    # Track how many minutes each subject actually receives.
    subject_studied_minutes = {
        subject["subject_name"]: 0
        for subject in subjects
    }
    activity_cycle = [
        "Learning",
        "Practice",
        "Revision",
        "Practice"
    ]

    timetable = []

    today = get_today()

    last_exam = max(exam_dates.values())

    final_study_date = last_exam - timedelta(days=1)

    current_date = today

    while current_date <= final_study_date:

        actual_day = current_date.strftime("%A")

        # Skip unavailable weekdays.
        if actual_day not in available_days:
            current_date += timedelta(days=1)
            continue

        current_time = datetime.combine(
            current_date, start_time
        )

        day_end = datetime.combine(
            current_date, end_time
        )

        studied_minutes = 0

        while studied_minutes < daily_limit:

            # Find subjects whose exams have not passed.
            eligible_subjects = [
                subject
                for subject in subjects
                if exam_dates[subject["subject_name"]] > current_date
            ]

            if not eligible_subjects:
                break

            remaining_minutes = daily_limit - studied_minutes

            duration = min(
                session_length,
                remaining_minutes
            )

            # Make sure the session fits in the available time.
            session_end = current_time + timedelta(
                minutes=duration
            )

            if session_end > day_end:
                break

            # Calculate subject priority.
            def calculate_score(subject):

                name = subject["subject_name"]

                priority_scores = {
                    "Low": 1,
                    "Medium": 2,
                    "High": 3
                }

                difficulty_scores = {
                    "Easy": 1,
                    "Moderate": 2,
                    "Difficult": 3
                }

                preparation_scores = {
                    "Not Started": 4,
                    "Beginner": 3,
                    "Intermediate": 2,
                    "Advanced": 1
                }

                priority = priority_scores.get(
                    subject["priority"], 1
                )

                difficulty = difficulty_scores.get(
                    subject["difficulty"], 1
                )

                preparation = preparation_scores.get(
                    subject["preparation_level"], 1
                )

                days_until_exam = (
                    exam_dates[name] - current_date
                ).days

                urgency = 1 + (
                    14 / (days_until_exam + 7)
                )

                previous_sessions = session_counts[name]

                base_score = (
                    priority * 2
                    + difficulty * 2
                    + preparation
                )

                target_minutes = subject_target_minutes.get(
                    name, 0
                )

                studied_minutes = subject_studied_minutes[name]

                if target_minutes > 0:
                    target_progress = (
                        studied_minutes / target_minutes
                    )

                    target_factor = max(
                        0.2,
                        1 - target_progress
                    )
                else:
                    target_factor = 1

                return (
                    base_score
                    * urgency
                    * target_factor
                    / (1 + previous_sessions * 0.20)
                )

            # Select the subject with the highest score.
            selected_subject = max(
                eligible_subjects,
                key=calculate_score
            )

            name = selected_subject["subject_name"]

            count = session_counts[name]

            activity = activity_cycle[
                count % len(activity_cycle)
            ]

            topics = subject_topics.get(name, [])

            if topics:
                topic = topics[count % len(topics)]
            else:
                topic = f"{name} study and practice"

            timetable.append({
                "date": current_date.isoformat(),
                "day": actual_day,
                "start_time": current_time.strftime("%H:%M"),
                "end_time": session_end.strftime("%H:%M"),
                "duration_minutes": duration,
                "subject": name,
                "activity": activity,
                "topic": topic,
                "description": (
                    f"{activity}: Study and practice "
                    f"{topic} for {name}."
                )
            })

            session_counts[name] += 1
            subject_studied_minutes[name] += duration
            studied_minutes += duration

            current_time = session_end

            # Add a break only if another session can fit.
            if studied_minutes < daily_limit:

                next_duration = min(
                    session_length,
                    daily_limit - studied_minutes
                )

                break_end = current_time + timedelta(
                    minutes=break_length
                )

                next_session_end = break_end + timedelta(
                    minutes=next_duration
                )

                if next_session_end <= day_end:

                    timetable.append({
                        "date": current_date.isoformat(),
                        "day": actual_day,
                        "start_time": current_time.strftime("%H:%M"),
                        "end_time": break_end.strftime("%H:%M"),
                        "duration_minutes": break_length,
                        "subject": "Break",
                        "activity": "Break",
                        "topic": "Short rest",
                        "description": "Take a short break."
                    })

                    current_time = break_end

                else:
                    break

        current_date += timedelta(days=1)

    return sorted(
        timetable,
        key=lambda item: (
            item["date"],
            item["start_time"]
        )
    )


def generate_study_plan(data, api_key):

    is_valid, errors = validate_student_data(data)

    if not is_valid:
        raise ValueError(
            "Input validation failed: " + "; ".join(errors)
        )

    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": build_user_prompt(data)
            }
        ],
        response_format={"type": "json_object"},
        reasoning_effort="low",
        include_reasoning=False,
        max_completion_tokens=12000
    )

    raw_result = response.choices[0].message.content

    if not raw_result:
        raise ValueError("The AI returned an empty response.")

    plan = json.loads(raw_result)

    structure_valid, structure_errors = (
        validate_json_structure(plan)
    )

    if not structure_valid:
        raise ValueError(
            "Invalid AI response structure: "
            + "; ".join(structure_errors)
        )

    # Generate the timetable using Python.
    plan["daily_schedule"] = generate_daily_timetable(
        data, plan
    )
    
    # Python generates valid dates and weekdays,
    # so no AI timetable validation warnings are needed.
    timetable_errors = []
    
    return plan, timetable_errors
