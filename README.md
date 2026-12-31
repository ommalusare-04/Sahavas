# 🏠 Sahavas – Roommate & Shared Accommodation Platform

**Find Your Room. Find Your Roommate. Live Better.**

Sahavas is a broker-free roommate and shared accommodation platform developed to connect people looking for rooms with property owners directly. The platform helps users find compatible roommates based on their lifestyle preferences, search available rooms, send interest requests, and communicate directly.

Our main goal is to make finding shared accommodation easier, affordable, and more convenient by eliminating unnecessary broker charges.

---

## 📌 Project Overview

Finding suitable accommodation in cities like Pune can be difficult, especially for students and working professionals. Traditional rental processes often involve brokers, additional fees, and difficulties finding compatible roommates.

Sahavas provides a digital platform where room seekers and property owners can connect directly without depending on brokers.

The platform also focuses on lifestyle compatibility to help people find roommates with similar habits and preferences.

## 🎯 Objectives

- Provide a broker-free accommodation platform.
- Connect room seekers and property owners directly.
- Reduce additional brokerage costs.
- Help users find compatible roommates.
- Provide room searching and filtering functionality.
- Enable direct communication between users.
- Make shared accommodation searching easier and faster.

## ✨ Key Features

### 1. User Authentication
- User registration.
- Secure login and logout.
- Password hashing.
- User account management.

### 2. User Profile Management
- Create and update user profiles.
- Manage personal information.
- Add lifestyle preferences.
- Display user information.

### 3. Room Listing
- Property owners can add room details.
- Display available accommodation.
- Show room information and facilities.
- Manage room listings.

### 4. Search and Filtering
- Search available rooms.
- Filter accommodation according to preferences.
- Find suitable shared accommodation.

### 5. Lifestyle-Based Roommate Matching
Sahavas helps users identify compatible roommates based on:

- Cleanliness preferences.
- Sleeping schedules.
- Food habits.
- Smoking preferences.
- Drinking preferences.
- Social lifestyle.
- Guest preferences.
- Work type.
- Pet preferences.

### 6. Interest Requests
- Room seekers can express interest in accommodation.
- Users can manage interest requests.
- Owners and seekers can connect.

### 7. Messaging System
- Direct communication between room seekers and owners.
- Search conversations.
- Chat with other users.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web framework |
| MySQL | Database |
| PyMySQL | Database connectivity |
| HTML5 | Web page structure |
| CSS3 | Styling |
| JavaScript | Frontend interactions |
| Werkzeug | Password security |
| Git & GitHub | Version control |
| Figma | UI/UX design |

## 🏗️ System Architecture

The application follows a client-server architecture.

```text
          USER
            |
            v
     FRONTEND (HTML/CSS/JS)
            |
            v
       FLASK BACKEND
            |
       +----+----+
       |         |
       v         v
  APPLICATION   MYSQL
    LOGIC      DATABASE
       |
       v
 ROOM MATCHING
 AND USER SERVICES
```

## 📂 Project Modules

1. Login and Registration
2. User Dashboard
3. Profile Management
4. Room Listing Management
5. Room Search and Filtering
6. Lifestyle Compatibility Matching
7. Interest Request Management
8. Messaging System

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.x
- MySQL Server
- Visual Studio Code
- Git

### Step 1: Clone the Repository

```bash
git clone 
```

### Step 2: Navigate to the Project Folder

```bash
cd Sahavas- https://github.com/ommalusare-04/Sahavas.git
```

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate Virtual Environment

For Windows:

```bash
venv\Scripts\activate
```

### Step 5: Install Dependencies

Install the required packages:

```bash
pip install flask pymysql werkzeug
```

Install any additional packages required by the project.

### Step 6: Configure MySQL Database

Configure the following database settings in your `config.py` file:

```python
MYSQL_HOST = "localhost"
MYSQL_PORT = 3306
MYSQL_USER = "your_username"
MYSQL_PASSWORD = "your_password"
MYSQL_DB = "your_database_name"
```

Create the required MySQL database and tables according to your project schema.

**Note:** Use your own database credentials. Do not upload passwords or sensitive configuration details to GitHub.

### Step 7: Run the Application

```bash
py app.py
```

Open the local URL displayed in your terminal in a web browser.

## 💻 Development Tools

- Visual Studio Code
- MySQL
- GitHub
- Figma
- Web Browser

## 🔒 Security

- Password hashing using Werkzeug.
- Database connectivity using PyMySQL.
- Database credentials maintained through configuration.
- User authentication and account management.

## 🚀 Future Enhancements

- Advanced roommate recommendation system.
- Improved compatibility scoring.
- Real-time messaging.
- Email notifications.
- Google Maps integration.
- Mobile application.
- Advanced property search.

## 👨‍💻 Project Information

**Project Name:** Sahavas

**Project Type:** Full-Stack Web Application

**Domain:** Roommate Finder & Shared Accommodation

**Development Location:** Pune, Maharashtra, India

**GitHub Repository:** [pravin-2206/Sahavas-](https://github.com/pravin-2206/Sahavas-)

**Developed Using:** Python, Flask, MySQL and Web Technologies

## 👥 Contributors

Developed as a collaborative project by Group 81 – CodeX.

## 📄 License

This project is developed for educational and academic purposes.

---

**Sahavas – Making Shared Living Simple, Affordable and Comfortable.** 🏠