# 🗳️ CivicVote – Online Vote Management System

A role-based web application for managing elections, voter participation, candidate applications and election results.

<p align="center">
  <a href="https://vote-management-system-pearl.vercel.app/">
    <img src="https://img.shields.io/badge/Live%20Demo-Visit%20CivicVote-blue?style=for-the-badge" alt="Live Demo"/>
  </a>
  <a href="https://github.com/Yogesh-BCA-Ds/vote-management-system-">
    <img src="https://img.shields.io/badge/GitHub-Source%20Code-black?style=for-the-badge&logo=github" alt="GitHub Repository"/>
  </a>
</p>CivicVote is a web-based election management system developed to simplify election administration through a centralised platform.

It provides separate experiences for three roles: Owner, Voter and Candidate. Each role has different permissions and responsibilities, helping organise election-related activities in a structured way.

📸 "View all CivicVote screenshots" (https://github.com/Yogesh-BCA-Ds/vote-management-system-/tree/main/screenshots)

🌐 "Explore the live application" (https://vote-management-system-pearl.vercel.app/)

«Disclaimer: CivicVote is an independent educational project. It is not affiliated with any government organisation or official election authority and has not been certified for conducting official public elections.»

---

## 📌 Table of Contents

- [Problem Statement](#-problem-statement)
- [Application Screenshots](#-application-screenshots)
- [Development Environment](#-development-environment)
- [Key Features](#-key-features)
- [User Roles](#-user-roles)
- [Owner Administration](#️-owner-administration)
- [Security Measures](#-security-measures)
- [Technology Stack](#️-technology-stack)
- [Project Structure](#️-project-structure)
- [Database](#️-database)
- [Live Deployment](#-live-deployment)
- [Running Locally](#-running-locally)
- [Developer](#‍-developer)
- [Copyright and Usage](#-copyright-and-usage)
- [Disclaimer](#️-disclaimer)

---

## 🎯 Problem Statement

Managing elections manually can make it difficult to organise voter records, verify eligibility, review candidate applications, prevent repeated voting and publish results.

CivicVote aims to bring these activities together in one application.

The system provides:

- Centralised election management.
- Role-based access to application features.
- Voter and candidate application workflows.
- Election scheduling and eligibility management.
- Controlled voting and result publication.

## 📸 Application Screenshots

The following screenshots demonstrate the application's public interface and available user workflows.

Note: Screenshots are illustrative demonstrations of the application and may contain sample data.

| Public homepage | Voter dashboard |
|:--:|:--:|
| ![CivicVote public homepage](screenshots/homepage.png) | ![Voter dashboard](screenshots/voter_dashboard.png) |

| Owner administration | Voter application review |
|:--:|:--:|
| ![Owner administration workspace](screenshots/admin_board.png) | ![Voter application review](screenshots/approval.png) |

| Development area |
|:--:|
| ![CivicVote development area](screenshots/development_area.png) |

More screenshots are available in the [screenshots directory](https://github.com/Yogesh-BCA-Ds/vote-management-system-/tree/main/screenshots).

## 💻 Development Environment

I developed CivicVote using antiX Linux, a lightweight Linux distribution based on Debian. I used the Sakura terminal to run development commands, manage the project with Git, install Python dependencies and start the application locally. This setup provided a simple, responsive workspace for building and testing the website.

---

## ✨ Key Features

- Three user roles: Owner, Voter and Candidate.
- Voter approval: Owner approval is required before a voter can participate in voting.
- Candidate approval: Candidate applications are reviewed by the Owner.
- One vote per election: The application enforces a one-vote-per-voter rule for each election.
- Region-based eligibility: Elections can have regional eligibility requirements.
- Election management: Create and manage election information.
- Election scheduling: Upcoming, ongoing and completed election statuses.
- Result publication: Results are made available according to the configured result date.
- Password recovery: Email OTP-based password recovery.
- Responsive interface: Designed for different screen sizes.
- Theme support: Light and dark appearance options.

---

## 👥 User Roles

CivicVote separates application functionality according to the user's role.

Role| Main responsibilities
Owner| Administrative management and election oversight
Voter| View eligible elections and participate in voting
Candidate| Submit candidate applications and access candidate features after approval

## 🛠️ Owner Administration

The Owner is responsible for managing the administrative side of CivicVote.

This part of the application is not generally visible to public visitors because administrative access is restricted to the designated Owner account.

The Owner's responsibilities include:

- Reviewing voter approval requests.
- Approving or rejecting voter applications.
- Reviewing candidate applications.
- Approving or rejecting candidates.
- Creating and managing elections.
- Configuring election schedules and eligibility requirements.
- Monitoring election-related information.
- Managing election results and publication.

The Owner account is created through a dedicated setup process rather than ordinary public registration.

This separation helps prevent ordinary users from obtaining administrative privileges through the registration interface.

---

## 🔐 Security Measures

Security has been considered throughout the development of CivicVote. The application incorporates several measures to protect accounts and restrict sensitive operations.

1. Password Hashing

Passwords are handled using Werkzeug's password-hashing functionality rather than being stored as plain text.

2. CSRF Protection

Flask-WTF CSRF protection is used to help protect form submissions against Cross-Site Request Forgery attacks.

3. Role-Based Access Control

Server-side authorization checks restrict protected operations according to the authenticated user's role.

4. Owner Privilege Protection

Administrative privileges are restricted to the designated Owner account. Ordinary registration does not provide a way to select the Owner role.

5. Voter Approval

The application checks voter approval before allowing voting participation.

6. Duplicate Voting Prevention

The application enforces a one-vote-per-voter rule within an election.

7. Email OTP Password Recovery

An email-based One-Time Password mechanism is used in the password recovery process.

8. Database Security Configuration

PostgreSQL is used for persistent data storage, with database connection details configured through environment variables.

9. Session and Authentication Checks

Protected application functionality requires authentication and appropriate authorization checks.

«Security note: These are application-level security measures, not a claim of complete security. CivicVote has not undergone an independent security audit and should not be used as certified infrastructure for official public elections.»

---

## 🛠️ Technology Stack

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask"/>
  <img src="https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white" alt="HTML5"/>
  <img src="https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white" alt="CSS3"/>
  <img src="https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black" alt="JavaScript"/>
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL"/>
  <img src="https://img.shields.io/badge/Neon-00E599?style=for-the-badge&logo=neon&logoColor=black" alt="Neon"/>
  <img src="https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white" alt="Vercel"/>
</p>

| Component | Technology |
|---|---|
| Programming language | Python |
| Backend framework | Flask |
| Frontend | HTML, CSS, JavaScript |
| Template engine | Jinja |
| Database | PostgreSQL |
| Database hosting | Neon |
| Password hashing | Werkzeug |
| CSRF protection | Flask-WTF |
| Email service | SMTP |
| Deployment | Vercel |
| Version control | Git and GitHub |

---

## 🏗️ Project Structure

The project follows a modular structure to keep application functionality, templates and static resources organised.

vote-management-system/
│
├── backend/
│
├── templates/
│
├── static/
│   ├── css/
│   │   └── pages/
│   │
│   └── js/
│
├── screenshots/
│
├── app.py
├── requirements.txt
├── vercel.json
└── README.md

---

## 🗄️ Database

CivicVote uses PostgreSQL, hosted through Neon.

The database stores application information such as:

- User accounts and roles.
- Voter and candidate application information.
- Election details and schedules.
- Candidate information.
- Voting-related records.
- Election results.

Database connection credentials are configured through environment variables rather than being included directly in the source code.

---

## 🚀 Live Deployment

The application is deployed using Vercel.

Live application:
https://vote-management-system-pearl.vercel.app/

GitHub repository:
https://github.com/Yogesh-BCA-Ds/vote-management-system-

Some administrative features are restricted to the designated Owner account and are therefore not available to ordinary public visitors.

---

## 💻 Running Locally

Prerequisites

- Python
- pip
- PostgreSQL database
- Git

1. Clone the repository

git clone https://github.com/Yogesh-BCA-Ds/vote-management-system-.git
cd vote-management-system-

2. Create a virtual environment

python -m venv venv

Activate it:

Linux/macOS:

source venv/bin/activate

Windows:

venv\Scripts\activate

3. Install dependencies

pip install -r requirements.txt

4. Configure environment variables

Create a ".env" file in the project root and configure the required database and application settings.

Do not commit real database credentials, SMTP passwords, secret keys or other sensitive values to GitHub.

5. Run the application

python app.py

Open the local application at the address displayed by Flask, usually:

http://127.0.0.1:5000/

«Database configuration and required environment variables must be completed before running the application. Follow the current project configuration for the exact variable names.»

---

## 👨‍💻 Developer

Developed by Yogesh

- GitHub: "@Yogesh-BCA-Ds" (https://github.com/Yogesh-BCA-Ds)
- Project: "CivicVote – Vote Management System" (https://github.com/Yogesh-BCA-Ds/vote-management-system-)
- Live Demo: "CivicVote" (https://vote-management-system-pearl.vercel.app/)

CivicVote represents my work in full-stack web application development, backend programming, database integration, authentication, access control and deployment.

---

## © Copyright and Usage

Copyright © 2026 Yogesh. All Rights Reserved.

CivicVote and its original source code are the work of the developer.

No permission is granted to copy, modify, redistribute, publish or commercially use this project's original source code without prior written permission from the copyright holder, except where applicable law provides otherwise.

Viewing or accessing this public repository does not grant a general licence to reuse its source code.

All third-party libraries and dependencies remain subject to their respective licences.

---

## ⚠️ Disclaimer

CivicVote is an independent educational software project developed to demonstrate election-management workflows and full-stack application development.

It is not an official election platform, has not been certified for public elections, and should not be considered a replacement for legally authorised election infrastructure.
