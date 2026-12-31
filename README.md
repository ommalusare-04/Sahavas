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

### 1. User Authentication And role Management
- User registration.
- Secure login and logout.
- Password hashing.
- User account management.
- Role-based access for Property Owners and Room Seekers.

### 2. Room Listing Management
- Property owners can add room details.
- Display available accommodation.
- Show room information and facilities.
- Add room photos and rental prices.
- Update and delete room listings.
- Manage room availability.

### 3. Search and Match Engine
- Search available rooms.
- Filter accommodation according to preferences.
- Search by location and budget.
- Find suitable shared accommodation.
- Match roommates based on lifestyle preferences.

### 4. Communication And request management
- Room seekers can send interest requests to property owners.
- Property owners can accept or reject requests.
- Users can view request status.
- Direct communication between room seekers and property owners.
- Manage conversations and messages.

### 5. Analytics & Compliance
- Display basic room listing statistics.
- Track received and sent interest requests.
- Monitor room availability.
- Maintain user and listing records.
- Ensure secure handling of user information.
- Apply basic data validation and access control.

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

1. User Authentication And role Management
2. Room Listing Management
3. Search and Match Engine
4. Communication And request management
5. Analytics & Compliance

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

**GitHub Repository:** [https://github.com/ommalusare-04/Sahavas.git](https://github.com/pravin-2206/Sahavas-)

**Developed Using:** Python, Flask, MySQL and Web Technologies

## 👥 Contributors

Developed as a collaborative project by Group 81 – CodeX.

## 📄 License

This project is developed for educational and academic purposes.

---

**Sahavas – Making Shared Living Simple, Affordable and Comfortable.** 🏠