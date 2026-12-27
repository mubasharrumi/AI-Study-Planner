
import streamlit as st
import pandas as pd

from datetime import date, timedelta
from study_planner import (
    generate_study_plan,
    validate_student_data
)


# ----------------------------------
# PAGE CONFIGURATION
# ----------------------------------

st.set_page_config(
    page_title="AI Study Planner",
    page_icon="📚",
    layout="wide"
)


# ----------------------------------
# APPLICATION HEADER
# ----------------------------------

st.title("📚 AI Study Planner")
st.subheader("Your personal AI-powered study assistant")

st.write(
    "Create a personalized study schedule based on "
    "your subjects, examination dates, preparation "
    "level, and available study time."
)

st.divider()


# ----------------------------------
# STUDENT INFORMATION FORM
# ----------------------------------

with st.form("study_planner_form"):

    st.header("1. Student Information")

    student_name = st.text_input(
        "Student Name",
        placeholder="Enter your name"
    )

    education_level = st.selectbox(
        "Education Level",
        [
            "High School",
            "Undergraduate",
            "Postgraduate",
            "Other"
        ]
    )

    st.divider()

    # ----------------------------------
    # SUBJECT INFORMATION
    # ----------------------------------

    st.header("2. Your Subjects")

    number_of_subjects = st.number_input(
        "How many subjects do you want to study?",
        min_value=1,
        max_value=10,
        value=3,
        step=1
    )

    subjects = []

    for i in range(int(number_of_subjects)):

        st.subheader(f"Subject {i + 1}")

        col1, col2 = st.columns(2)

        with col1:

            subject_name = st.text_input(
                "Subject Name",
                key=f"subject_name_{i}"
            )

            difficulty = st.selectbox(
                "Difficulty",
                ["Easy", "Moderate", "Difficult"],
                key=f"difficulty_{i}"
            )

            preparation = st.selectbox(
                "Preparation Level",
                [
                    "Not Started",
                    "Beginner",
                    "Intermediate",
                    "Advanced"
                ],
                key=f"preparation_{i}"
            )

        with col2:

            priority = st.selectbox(
                "Priority",
                ["Low", "Medium", "High"],
                key=f"priority_{i}"
            )

            exam_date = st.date_input(
                "Examination Date",
                value=date.today() + timedelta(days=30 + i * 7),
                min_value=date.today(),
                key=f"exam_date_{i}"
            )

        subjects.append({
            "subject_name": subject_name.strip(),
            "difficulty": difficulty,
            "preparation_level": preparation,
            "priority": priority,
            "exam_date": exam_date.isoformat()
        })

        st.divider()

    # ----------------------------------
    # STUDY AVAILABILITY
    # ----------------------------------

    st.header("3. Study Availability")

    col1, col2 = st.columns(2)

    with col1:

        daily_study_hours = st.number_input(
            "Daily Study Hours",
            min_value=1.0,
            max_value=16.0,
            value=4.0,
            step=0.5
        )

        start_time = st.time_input(
            "Preferred Start Time",
            value=pd.Timestamp("09:00").time()
        )

        session_duration = st.selectbox(
            "Study Session Duration (minutes)",
            [30, 45, 60, 90],
            index=2
        )

    with col2:

        end_time = st.time_input(
            "Preferred End Time",
            value=pd.Timestamp("14:00").time()
        )

        break_duration = st.selectbox(
            "Break Duration (minutes)",
            [5, 10, 15, 20, 30],
            index=2
        )

    available_days = st.multiselect(
        "Which days can you study?",
        [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ],
        default=[
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday"
        ]
    )

    st.divider()

    # ----------------------------------
    # STUDY PREFERENCES
    # ----------------------------------

    st.header("4. Study Preferences")

    study_goal = st.selectbox(
        "Your Study Goal",
        [
            "Achieve excellent grades",
            "Pass all examinations",
            "Improve weak subjects",
            "Prepare for upcoming examinations",
            "Build strong subject knowledge"
        ]
    )

    learning_method = st.selectbox(
        "Preferred Learning Method",
        [
            "Mixed",
            "Reading",
            "Practice Questions",
            "Video Learning",
            "Problem Solving"
        ]
    )

    additional_instructions = st.text_area(
        "Additional Instructions (Optional)",
        placeholder=(
            "Example: Give extra attention to Mathematics "
            "and include regular practice questions."
        )
    )

    submitted = st.form_submit_button(
        "🚀 Generate My Study Plan",
        use_container_width=True
    )


# ----------------------------------
# GENERATE STUDY PLAN
# ----------------------------------

if submitted:

    student_data = {
        "student_profile": {
            "name": student_name.strip(),
            "education_level": education_level
        },

        "subjects": subjects,

        "study_availability": {
            "daily_study_hours": daily_study_hours,
            "start_time": start_time.strftime("%H:%M"),
            "end_time": end_time.strftime("%H:%M"),
            "available_days": available_days,
            "session_duration": session_duration,
            "break_duration": break_duration
        },

        "additional_preferences": {
            "study_goal": study_goal,
            "learning_method": learning_method,
            "additional_instructions": additional_instructions
        }
    }

    is_valid, errors = validate_student_data(student_data)

    if not is_valid:

        st.error("Please correct the following input errors:")

        for error in errors:
            st.write(f"- {error}")

    else:

        try:

            api_key = st.secrets["GROQ_API_KEY"]

            with st.spinner(
                "Your AI study planner is preparing your schedule..."
            ):

                plan, timetable_errors = generate_study_plan(
                    student_data,
                    api_key
                )
            st.write("DEBUG - Timetable sessions:", len(plan.get("daily_schedule", [])))
            
            st.write("DEBUG - Available days:", student_data["study_availability"]["available_days"])
            
            st.write("DEBUG - Exam dates:", [subject["exam_date"] for subject in student_data["subjects"]])
            st.session_state["study_plan"] = plan
            st.session_state["student_data"] = student_data
            st.session_state["timetable_errors"] = timetable_errors

            st.success("Your study plan has been generated!")

        except Exception as error:

            st.error(
                f"Study plan generation failed: {error}"
            )


# ----------------------------------
# DISPLAY GENERATED STUDY PLAN
# ----------------------------------

if "study_plan" in st.session_state:

    plan = st.session_state["study_plan"]

    st.divider()
    st.header("📊 Your Personalized Study Plan")

    # Strategy
    st.subheader("1. Personalized Strategy")
    st.json(plan["personalized_strategy"])

    # Feasibility
    st.subheader("2. Feasibility Analysis")
    st.json(plan["feasibility_analysis"])

    # Timetable
    st.subheader("3. Daily Timetable")

    if plan["daily_schedule"]:

        schedule_df = pd.DataFrame(
            plan["daily_schedule"]
        )

        st.dataframe(
            schedule_df,
            use_container_width=True,
            hide_index=True
        )
        # DEBUG: Calculate actual study hours per subject
        subject_minutes = {}

        for session in plan["daily_schedule"]:
            subject = session.get("subject")

            if subject == "Break":
                continue

            duration = session.get("duration_minutes", 0)

            subject_minutes[subject] = (
                subject_minutes.get(subject, 0) + duration
            )

        st.write("DEBUG - Subject study hours:")

        for subject, minutes in subject_minutes.items():
            st.write(subject, round(minutes / 60, 2))
        csv_data = schedule_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "⬇️ Download Daily Timetable (CSV)",
            data=csv_data,
            file_name="study_timetable.csv",
            mime="text/csv"
        )

    else:

        st.warning(
            "The AI did not generate any valid timetable sessions."
        )

    # Weekly Roadmap
    st.subheader("4. Weekly Roadmap")
    st.json(plan["weekly_roadmap"])

    # Subject Plans
    st.subheader("5. Subject-wise Study Plan")
    st.json(plan["subject_wise_plan"])

    # Revision
    st.subheader("6. Revision Schedule")
    st.json(plan["revision_schedule"])

    # Priority
    st.subheader("7. Priority Analysis")
    st.json(plan["priority_analysis"])

    # Recommendations
    st.subheader("8. Study Recommendations")
    st.json(plan["study_recommendations"])

    # Validation warnings
    if st.session_state.get("timetable_errors"):

        with st.expander("Timetable validation warnings"):

            for warning in st.session_state["timetable_errors"]:
                st.write(f"- {warning}")
