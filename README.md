# 🪔 AGAL – Empowering Rural Communities

**Your skills have value. Your time matters. Our community grows together.**

Developed by **Team Kaizer**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?logo=flask) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black) ![IoT](https://img.shields.io/badge/IoT-ESP32-maroon) ![Languages](https://img.shields.io/badge/Languages-4-gold)

[Website](https://agal-e09y.onrender.com/) · [Wokwi Hardware Simulation](https://wokwi.com/projects/482548064346961921)

## About AGAL

AGAL is a women-centric rural service management platform designed to reduce the burden of everyday household responsibilities, create local earning opportunities and enable women to spend more time on education, skill development and personal growth.

The platform connects customers, local service providers, learners and administrators through a unified multilingual interface. AGAL combines community-based service delivery, voice accessibility, skill development and IoT-enabled proximity monitoring.

## Problem Statement

Household responsibilities can limit the time available to rural women for education, employment and skill enhancement. At the same time, skilled local workers may lack accessible channels to find employment opportunities. Language barriers, digital literacy and safety concerns can further restrict participation.

AGAL addresses these challenges by connecting local demand with local skills through an accessible digital platform.

## Key Features

| Feature | Description |
| --- | --- |
| Service booking | Request local household and essential services. |
| Service provider registration | Apply for service opportunities and manage assigned work. |
| Share a Task | Connect community members through shared responsibilities and task requests. |
| Skill development | Join learning opportunities to improve employability. |
| Multilingual interface | English, Tamil, Hindi and Telugu. |
| Voice accessibility | Speech input and spoken guidance for supported interactions and browsers. |
| Water supply updates | Access community water supply information. |
| Reward system | Recognize service completion and customer feedback. |
| Admin dashboard | Review providers, manage requests and assign services. |
| Provider monitoring | View proximity readings, provider IDs, service locations and customer details in an admin-only page. |

## Services

- Household assistance, including dishwashing
- Plumbing and electrical services
- Laundry and grocery assistance
- Water supply assistance
- Goorka night-watch service
- Bike transport and community assistance

## Provider Monitoring and IoT

AGAL includes an administrator-only monitoring page with a visual proximity alert. The hardware simulation uses an ESP32-C3, an HC-SR04 ultrasonic distance sensor and a potentiometer representing pressure input.

The current website monitoring endpoint accepts distance readings for two configured provider IDs. A distance below 50 cm triggers a proximity warning with an animated red circle. Proximity alone does not establish that a person is in danger; the alert is intended to support human review.

| Provider ID | Service | Example distance | Status |
| --- | --- | --- | --- |
| AGAL001 | Dishwashing | 250 cm | Normal |
| AGAL002 | Electrician | 20 cm | Close proximity alert |

The example assignments are demonstration records. Live distance updates require configuring device authentication and connecting the Wokwi sketch to the backend. Pressure readings are part of the hardware simulation, not the current monitoring API. Customer information is restricted to the administrator interface.

## System Architecture

```mermaid
flowchart TD
    A[Customers / Providers / Learners] --> B[Multilingual Web Interface]
    C[Administrator] --> B
    B --> D[Flask REST API]
    D --> E[(SQLAlchemy Database)]
    D --> F[Voice Services]
    G[ESP32-C3 and Distance Sensor] -. Configured HTTP integration .-> D
    D --> H[Admin Provider Monitoring]
```

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, Flask |
| Database | SQLAlchemy, SQLite for local development, PostgreSQL support |
| Authentication | Flask sessions, Werkzeug password hashing |
| Voice | Browser speech capabilities, Edge TTS |
| Hardware simulation | ESP32-C3, HC-SR04, Wokwi |
| Deployment | Render, Gunicorn |
| Version control | Git, GitHub |

## Project Structure

```text
AGAL/
├── app.py                 # Flask backend, database models and APIs
├── requirements.txt       # Python dependencies
├── templates/
│   └── index.html         # Website interface and client-side logic
└── README.md              # Project documentation
```

## Getting Started

### 1. Clone the repository

Clone your AGAL GitHub repository and open its root folder in a terminal.

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Create a `.env` file in the project root:

```dotenv
SECRET_KEY=replace_with_your_generated_secret
DATABASE_URL=sqlite:///agal.db
```

For optional sensor integration, configure separate private keys:

```dotenv
AGAL_SENSOR_KEY_AGAL001=replace_with_private_device_key_1
AGAL_SENSOR_KEY_AGAL002=replace_with_private_device_key_2
```

Never commit `.env`, database files containing personal information or private device keys to GitHub.

### 5. Run the application

```bash
python app.py
```

Open `http://127.0.0.1:5002` in your browser. Use an authorized administrator account to access administrative features.

## Selected API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/register` | Register an account |
| POST | `/api/login` | Authenticate a user |
| POST | `/api/logout` | End a session |
| GET | `/api/me` | Retrieve current user |
| GET / POST | `/api/bookings` | View or create service bookings |
| POST | `/api/providers/register` | Register as a service provider |
| GET / POST | `/api/tasks` | View or create community tasks |
| POST | `/api/learner/join` | Join as a learner |
| GET / POST | `/api/water` | Access or submit water updates, subject to authorization |
| GET | `/api/rewards` | Retrieve reward information |
| GET | `/api/admin/provider-monitoring` | Retrieve admin-only monitoring information |
| POST | `/api/safety/readings` | Submit authenticated distance readings |

## Deployment

AGAL is designed for deployment on Render using the following commands:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

Configure `SECRET_KEY` and `DATABASE_URL` in the hosting environment. Use a persistent database for deployed data and HTTPS for authenticated requests.

## Sustainable Development Goals

- **SDG 5 – Gender Equality:** Reduce barriers to women's participation and economic opportunities.
- **SDG 8 – Decent Work and Economic Growth:** Support local employment and service-based earning opportunities.
- **SDG 4 – Quality Education:** Encourage skill development and lifelong learning.

## Future Scope

- Live hardware deployment and validated proximity monitoring.
- Dynamic monitoring linked to real provider assignments.
- Assisted booking for people without smartphones.
- Partnerships with local institutions and eligible government schemes to explore subsidized service delivery, subject to formal approval.
- Expansion to additional rural communities.

## Team

**Team Kaizer – AGAL**

Building technology that supports rural communities through skills, services, accessibility and shared responsibilities.

---

**AGAL — Lighting the way towards an empowered community.**
