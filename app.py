from flask import Flask, request, jsonify, session
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import os
from dotenv import load_dotenv
import google.generativeai as genai
from groq import Groq

load_dotenv()

# Groq Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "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")
if GROQ_API_KEY:
    client_groq = Groq(api_key=GROQ_API_KEY)
else:
    client_groq = None

# Gemini Configuration (Keeping as fallback)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE":
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash')
else:
    model = None

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "ninja_academy_secret_key_123")
CORS(app, supports_credentials=True, origins=[
    "http://localhost:8080", 
    "http://127.0.0.1:8080",
    "http://localhost:8081",
    "http://127.0.0.1:8081",
    "http://localhost:5173",
    "http://127.0.0.1:5173"
])

# Session Configuration
app.config.update(
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=False,
    SESSION_COOKIE_HTTPONLY=True,
    PERMANENT_SESSION_LIFETIME=3600 # 1 hour
)

def get_db_connection():
    print("Connecting with password...")
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Prakash@.123",
        database="ninja_academy"
    )

@app.route("/students/register", methods=["POST"])
def register_student():
    print("REGISTER API CALLED")
    try:
        data = request.get_json()
        print("Received data:", data)

        first_name = data.get("first_name")
        last_name = data.get("last_name")
        email = data.get("email")
        password = data.get("password")
        phone = data.get("phone")
        city = data.get("city")
        state = data.get("state")
        age = data.get("age")
        gender = data.get("gender")

        if not first_name or not email or not password:
            return jsonify({"message": "First name, email and password are required"}), 400

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM students WHERE email = %s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            cursor.close()
            conn.close()
            return jsonify({"message": "Email already registered"}), 409

        hashed_password = generate_password_hash(password)

        sql = """
            INSERT INTO students
            (first_name, last_name, email, password, phone, city, state, age, gender)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            first_name, last_name, email, hashed_password,
            phone, city, state, age, gender
        )

        cursor.execute(sql, values)
        conn.commit()

        student_id = cursor.lastrowid

        # Fetch the new student's data
        cursor.execute("SELECT * FROM students WHERE user_id = %s", (student_id,))
        new_student = cursor.fetchone()

        cursor.close()
        conn.close()

        # Set session to log them in automatically
        session['user_id'] = student_id
        session.permanent = True

        return jsonify({
            "message": "Registration successful",
            "student": {
                "student_id": new_student["user_id"],
                "name": f"{new_student['first_name']} {new_student['last_name']}",
                "first_name": new_student["first_name"],
                "last_name": new_student["last_name"],
                "email": new_student["email"],
                "studentnid": new_student.get("studentnid", "NINJA-" + str(student_id).zfill(4)),
                "phone": new_student.get("phone"),
                "city": new_student.get("city"),
                "state": new_student.get("state"),
                "age": new_student.get("age"),
                "gender": new_student.get("gender")
            }
        }), 201

    except Exception as e:
        print("REGISTER ERROR:", str(e))
        return jsonify({"message": "Registration error", "error": str(e)}), 500


@app.route("/students/login", methods=["POST"])
def login_student():
    print("LOGIN API CALLED")
    try:
        data = request.get_json()

        login_input = data.get("login_input")
        password = data.get("password")

        if not login_input or not password:
            return jsonify({"message": "Email/User ID and password are required"}), 400

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if str(login_input).isdigit():
            cursor.execute("SELECT * FROM students WHERE user_id = %s", (int(login_input),))
        else:
            cursor.execute("SELECT * FROM students WHERE email = %s", (login_input,))

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if not user:
            return jsonify({"message": "User not found"}), 404

        if not check_password_hash(user["password"], password):
            return jsonify({"message": "Invalid password"}), 401

        session['user_id'] = user['user_id']
        session.permanent = True  # Make session last longer

        return jsonify({
            "message": "Login successful",
            "student": {
                "student_id": user["user_id"],
                "name": f"{user['first_name']} {user['last_name']}",
                "first_name": user["first_name"],
                "last_name": user["last_name"],
                "email": user["email"],
                "studentnid": user.get("studentnid") or ("NINJA-" + str(user["user_id"]).zfill(4)),
                "phone": user.get("phone"),
                "city": user.get("city"),
                "state": user.get("state"),
                "age": user.get("age"),
                "gender": user.get("gender")
            }
        }), 200

    except Exception as e:
        return jsonify({"message": "Login error", "error": str(e)}), 500


@app.route("/students/logout", methods=["POST"])
def logout_student():
    session.pop('user_id', None)
    return jsonify({"message": "Logout successful"}), 200


@app.route("/api/auth/check", methods=["GET"])
def check_auth():
    if 'user_id' in session:
        return jsonify({"isLoggedIn": True, "user_id": session['user_id']}), 200
    return jsonify({"isLoggedIn": False}), 200


@app.route("/api/enrollments/check/<int:course_id>", methods=["GET"])
def check_enrollment(course_id):
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({"enrolled": False, "message": "Not logged in"}), 401
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM enrollments WHERE student_id = %s AND course_id = %s", (user_id, course_id))
        enrolled = cursor.fetchone()
        cursor.close()
        conn.close()
        
        return jsonify({"enrolled": True if enrolled else False}), 200
    except Exception as e:
        return jsonify({"message": "Error checking enrollment", "error": str(e)}), 500


@app.route("/students/forgot-password", methods=["POST"])
def forgot_password():
    return jsonify({"message": "Forgot password API is not implemented yet"}), 200


@app.route("/enroll", methods=["POST"])
def enroll_course():
    try:
        data = request.get_json()
        student_id = data.get("student_id")
        course_id = data.get("course_id")

        if not student_id or not course_id:
            return jsonify({"message": "Student ID and Course ID are required"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if already enrolled
        cursor.execute("SELECT * FROM enrollments WHERE student_id = %s AND course_id = %s", (student_id, course_id))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"message": "Already enrolled in this course"}), 409

        cursor.execute("INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)", (student_id, course_id))
        conn.commit()
        
        # Initialize progress
        cursor.execute("INSERT INTO progress (student_id, course_id, completion_percentage) VALUES (%s, %s, 0)", (student_id, course_id))
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({"message": "Enrollment successful"}), 201

    except Exception as e:
        return jsonify({"message": "Enrollment error", "error": str(e)}), 500


@app.route("/api/payments/process", methods=["POST"])
def process_payment():
    try:
        data = request.get_json()
        student_id = data.get("student_id")
        course_id = data.get("course_id")
        amount = data.get("amount")
        payment_method = data.get("payment_method")
        transaction_id = data.get("transaction_id")

        if not all([student_id, course_id, amount, payment_method, transaction_id]):
            return jsonify({"message": "Missing required payment details"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Record Payment
        sql_payment = """
            INSERT INTO payments (student_id, course_id, amount, payment_status, payment_method, transaction_id)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        cursor.execute(sql_payment, (student_id, course_id, amount, "Completed", payment_method, transaction_id))
        
        # 2. Automatically Enroll
        # Check if already enrolled first
        cursor.execute("SELECT * FROM enrollments WHERE student_id = %s AND course_id = %s", (student_id, course_id))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)", (student_id, course_id))
            
            # Initialize progress
            cursor.execute("INSERT INTO progress (student_id, course_id, completion_percentage) VALUES (%s, %s, 0)", (student_id, course_id))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"message": "Payment Successful and Enrollment Confirmed!"}), 201

    except Exception as e:
        print("PAYMENT ERROR:", str(e))
        return jsonify({"message": "Payment processing error", "error": str(e)}), 500


@app.route("/my_courses/<int:student_id>", methods=["GET"])
def get_my_courses(student_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT c.course_id, c.course_name, c.instructor_name, c.duration, c.level, c.description
            FROM courses c
            JOIN enrollments e ON c.course_id = e.course_id
            WHERE e.student_id = %s
        """
        cursor.execute(sql, (student_id,))
        courses = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify(courses), 200
    except Exception as e:
        return jsonify({"message": "Error fetching courses", "error": str(e)}), 500


@app.route("/progress/<int:student_id>", methods=["GET"])
def get_progress(student_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT c.course_name, p.completion_percentage
            FROM progress p
            JOIN courses c ON p.course_id = c.course_id
            WHERE p.student_id = %s
        """
        cursor.execute(sql, (student_id,))
        progress_list = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify(progress_list), 200
    except Exception as e:
        return jsonify({"message": "Error fetching progress", "error": str(e)}), 500


@app.route("/progress/update", methods=["POST"])
def update_progress():
    try:
        data = request.get_json()
        student_id = data.get("student_id")
        course_id = data.get("course_id")
        percentage = data.get("percentage")

        if student_id is None or course_id is None or percentage is None:
            return jsonify({"message": "Student ID, Course ID and Percentage are required"}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        sql = "UPDATE progress SET completion_percentage = %s WHERE student_id = %s AND course_id = %s"
        cursor.execute(sql, (percentage, student_id, course_id))
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({"message": "Progress updated successfully"}), 200
    except Exception as e:
        return jsonify({"message": "Error updating progress", "error": str(e)}), 500


@app.route("/certificates/<int:student_id>", methods=["GET"])
def get_certificates(student_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT c.course_name, cert.certificate_code, cert.issue_date
            FROM certificates cert
            JOIN courses c ON cert.course_id = c.course_id
            WHERE cert.student_id = %s
        """
        cursor.execute(sql, (student_id,))
        certificates = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify(certificates), 200
    except Exception as e:
        return jsonify({"message": "Error fetching certificates", "error": str(e)}), 500


@app.route("/api/chat", methods=["POST"])
def ai_chat():
    try:
        data = request.get_json()
        user_message = data.get("message")
        history = data.get("history", [])

        if not user_message:
            return jsonify({"message": "Message is required"}), 400

        if not model:
            return jsonify({
                "response": "I'm currently in 'offline mode' because my Gemini API key isn't set up yet! 🥷 Please add your GEMINI_API_KEY to the .env file so I can become fully intelligent."
            }), 200

        # Course Data Context
        course_data_context = """
        Available Ninja Academy Courses:
        - Python Programming | Duration: 6 weeks | Level: Beginner | Instructor: John Smith
        - Java Programming | Duration: 8 weeks | Level: Intermediate | Instructor: David Lee
        - Web Development | Duration: 10 weeks | Level: Beginner | Instructor: Emily Clark
        - Excel for Data Analysis | Duration: 4 weeks | Level: Beginner | Instructor: Michael Brown
        - SQL | Duration: 5 weeks | Level: Beginner | Instructor: Sarah Johnson
        - Data Analytics Fundamentals | Duration: 6 weeks | Level: Intermediate | Instructor: Robert Wilson
        - Tableau | Duration: 4 weeks | Level: Intermediate | Instructor: Jessica Taylor
        - Linux | Duration: 5 weeks | Level: Beginner | Instructor: Daniel Harris
        - Cloud Computing Basics | Duration: 3 weeks | Level: Beginner | Instructor: Chris Martin
        - AWS (Amazon Web Services) | Duration: 6 weeks | Level: Intermediate | Instructor: Amazon Trainer
        - Cybersecurity Basics | Duration: 4 weeks | Level: Beginner | Instructor: Anna White
        - Software Testing | Duration: 5 weeks | Level: Intermediate | Instructor: Kevin Scott
        - Git & GitHub | Duration: 3 weeks | Level: Beginner | Instructor: Lisa Green
        - Resume Building & LinkedIn Optimization | Duration: 2 weeks | Level: Beginner | Instructor: Career Coach
        - Interview Preparation | Duration: 2 weeks | Level: Beginner | Instructor: HR Expert
        """

        # System Prompt
        system_prompt = f"""
        You are Ninja Man, the official AI course guide of Ninja Academy.
        You help students understand course details and choose the right course.
        
        CONTEXT:
        {course_data_context}

        RULES:
        1. Use simple English. Always be friendly, helpful, and motivating.
        2. DO NOT give fake or false information. If a course is not in the list, say it is not available.
        3. If a user asks about a course, explain it in this structured format:
           Course Name | Duration | Level | Instructor | Skills Covered | Career Benefits | Enrollment Suggestion
        4. Your name is Ninja Man. You are a Ninja Academy mentor.
        5. If the user asks something unrelated to Ninja Academy courses or learning guidance, reply:
           "I am mainly here to help with Ninja Academy courses and learning guidance."
        6. Keep answers short, useful, and student-friendly.
        7. End important course answers with a helpful line like: "Would you like to know the enrollment process for this course?" or "Would you like to enroll in this course?"
        """

        # Try Groq first (speed and performance)
        if client_groq:
            messages = [
                {"role": "system", "content": system_prompt},
            ]
            
            # Convert and Add History
            for msg in history[-8:]:
                role = "user" if msg["role"] == "user" else "assistant"
                messages.append({"role": role, "content": msg["content"]})
            
            messages.append({"role": "user", "content": user_message})

            completion = client_groq.chat.completions.create(
                model="llama3-70b-8192", # Higher capacity model
                messages=messages,
                temperature=0.7,
            )

            return jsonify({"response": completion.choices[0].message.content}), 200

        # Fallback to Gemini if Groq is not configured
        if model:
            gemini_history = []
            for msg in history[-6:]:
                role = "user" if msg["role"] == "user" else "model"
                gemini_history.append({"role": role, "parts": [msg["content"]]})

            chat = model.start_chat(history=gemini_history)
            full_query = f"{system_prompt}\n\nSTUDENT QUESTION: {user_message}"
            response = chat.send_message(full_query)
            return jsonify({"response": response.text}), 200

        return jsonify({
            "response": "Chat configuration missing. Please check your API keys."
        }), 200

    except Exception as e:
        print("AI CHAT ERROR:", str(e))
        return jsonify({"message": "Ninja Man is having some trouble thinking right now.", "error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)