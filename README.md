# SecureVision – Smart Intrusion Detection System

**An intelligent, computer-vision-based security application for detecting and monitoring unknown individuals using facial recognition technology.**

SecureVision is a Smart Intrusion Detection System that integrates facial detection and recognition using OpenCV's YuNet and SFace models with a web-based dashboard powered by FastAPI.

The system is designed to identify a registered owner, detect unfamiliar individuals, trigger security alerts, and maintain records of detected intrusion events.

---

## Project Overview

SecureVision combines computer vision, facial recognition, automated alerts, and a web-based monitoring interface to provide a computer-based security solution.

The application uses a webcam connected to the host computer to monitor its surroundings. Detected faces are processed and compared against the registered owner's facial data. When an unknown individual is detected, the system can generate an alert and retain evidence locally.

## Key Features

- **Facial Detection:** Uses the YuNet deep-learning model to detect faces from webcam frames.
- **Facial Recognition:** Uses the SFace model to generate facial embeddings and compare detected faces against the registered owner.
- **Owner Registration:** Supports registration and storage of the owner's facial recognition data.
- **Unknown-Person Detection:** Identifies faces that do not sufficiently match the registered owner.
- **Automated Alarm:** Triggers an audible warning through the Windows PC speaker when an unknown person is detected.
- **Web-Based Dashboard:** Provides an interface for monitoring and managing security-related information.
- **Evidence Management:** Supports local storage of intrusion-related evidence.
- **Activity History:** Maintains records of security events.
- **Notifications:** Includes notification functionality, with external delivery dependent on provider configuration.
- **Cloud Backup:** Supports optional cloud evidence uploads when the required credentials are configured.
- **Theme Management:** Provides dashboard theme switching.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core application development |
| FastAPI | Backend and web application |
| OpenCV | Computer vision and image processing |
| YuNet | Facial detection |
| SFace | Facial recognition |
| NumPy | Numerical operations and facial embeddings |
| HTML | Dashboard structure |
| CSS | Dashboard styling |
| JavaScript | Dashboard interactions |
| SQLite | Local database storage |
| Git & GitHub | Version control and project hosting |

## Project Structure

```text
SecureVision-Intrusion-System/
│
├── app/
│   ├── __init__.py
│   ├── alarm.py
│   ├── api.py
│   ├── camera_service.py
│   ├── cloud_backup.py
│   ├── database.py
│   ├── evidence_manager.py
│   ├── intrusion_monitor.py
│   ├── notifications.py
│   └── vision_engine.py
│
├── intrusion_models/
│   ├── yunet.onnx
│   └── sface.onnx
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── images/
│   └── js/
│       ├── dashboard.js
│       ├── notifications.js
│       ├── owner.js
│       └── people.js
│
├── templates/
│   ├── activity.html
│   ├── dashboard.html
│   ├── evidence.html
│   ├── forgot_password.html
│   ├── history.html
│   ├── login.html
│   ├── notifications.html
│   ├── owner.html
│   ├── people.html
│   ├── recognition.html
│   ├── reports.html
│   ├── reset_password.html
│   └── settings.html
│
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── run.py
```

*Note: Runtime-generated data, including the local database and registered owner's biometric information, is not included in the public repository.*

## Installation and Setup

### Requirements

- Windows 10 or Windows 11
- Python 3.10 or later
- A built-in or connected webcam
- Git (for cloning the repository)

### 1. Clone the Repository

Open PowerShell or Git Bash and run:

```bash
git clone https://github.com/LesediM20/SecureVision-Intrusion-System.git
```

Navigate into the project directory:

```bash
cd SecureVision-Intrusion-System
```

### 2. Create a Virtual Environment

```bash
py -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
```

Install the required packages:

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a copy of `.env.example` and name it `.env`.

Configure the required environment variables, including:

- `DASHBOARD_PASSWORD`
- `SESSION_SECRET`

Use a strong dashboard password and a long, randomly generated session secret.

Do not upload your `.env` file to GitHub.

### 5. Configure Owner Registration

The application requires the registered owner's facial data for recognition.

The owner registration file is stored locally:

```text
intrusion_data/owner_face.npy
```

This file contains biometric information and must not be shared publicly or committed to GitHub.

Register the owner using the application's supported owner-registration functionality.

### 6. Verify the Recognition Models

The repository includes the following pre-trained models:

```text
intrusion_models/yun
