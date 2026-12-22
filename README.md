# ✦ VEXORA AI

### INTELLIGENCE REIMAGINED

**An AI-Powered Student Assistant Chatbot**

VEXORA AI is an intelligent conversational assistant that combines Google's Gemini AI with a structured FAQ Knowledge Base to deliver relevant answers to user queries through a modern conversational interface.

<p align="center">
  <a href="https://vexora-ai-37vgc4ss6kctb6qykerig5.streamlit.app/">
    <strong>✦ EXPERIENCE VEXORA AI — LIVE DEMO</strong>
  </a>
</p>

---

## 📌 About the Project

VEXORA AI is a web-based chatbot designed to provide quick and relevant answers to frequently asked questions and general queries.

It uses a hybrid response system that combines a predefined FAQ Knowledge Base with Google's Gemini AI.

When a user submits a question, the application first searches the FAQ database for a relevant answer. If a suitable match is found, the stored answer is displayed. Otherwise, the system automatically uses Gemini AI to generate a response.

This approach combines structured information retrieval with generative AI to create an intelligent student assistant.

## ✨ Key Features

- **User Authentication** – Secure login and signup functionality using Supabase Auth.
- **AI-Powered Conversations** – Generates intelligent responses using Google Gemini AI.
- **FAQ Knowledge Base** – Stores frequently asked questions and their corresponding answers.
- **Smart FAQ Matching** – Uses text similarity matching to identify relevant FAQ entries.
- **Intelligent AI Fallback** – Automatically uses Gemini AI when no suitable FAQ match is found.
- **Answer Source Indicator** – Identifies whether a response comes from the FAQ Knowledge Base or Gemini AI.
- **Chat History** – Stores conversations using Supabase.
- **Conversation Management** – Supports managing saved conversations.
- **Premium User Interface** – Features a minimal Midnight Black and Champagne Gold theme.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Streamlit | Web application interface |
| Google Gemini API | AI response generation |
| Supabase | Backend and database |
| Supabase Auth | User authentication |
| Git | Version control |
| GitHub | Source code hosting |
| Streamlit Community Cloud | Application deployment |

## ⚙️ Installation and Setup

### Prerequisites

- Python
- Git
- Google Gemini API key
- Supabase project and credentials

### 1. Clone the Repository

```bash
git clone https://github.com/anniemary301007-boop/VEXORA-AI.git
cd VEXORA-AI
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root directory and add:

```env
GEMINI_API_KEY=your_gemini_api_key
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key
```

Replace the placeholder values with your actual credentials.

**Note:** Never upload your `.env` file or secret API keys to GitHub.

### 4. Run the Application

```bash
python -m streamlit run app.py
```

The application will be available at:

`http://localhost:8501`

## 🗄️ Backend and Database

VEXORA AI uses Supabase for backend services and data management.

The application uses:

- **Supabase Authentication** – Manages user login and signup.
- **Chats Table** – Stores user conversations and chat history.
- **FAQs Table** – Stores frequently asked questions and answers.
- **Row Level Security (RLS)** – Helps control database access.

## 🔐 Security

- API credentials are managed through environment variables.
- Secret configuration files are excluded using `.gitignore`.
- Supabase Row Level Security is enabled for database access.

## 🌐 Live Application

**Live Demo:**  
https://vexora-ai-37vgc4ss6kctb6qykerig5.streamlit.app/

**GitHub Repository:**  
https://github.com/anniemary301007-boop/VEXORA-AI

## 🎯 Project Objective

The objective of VEXORA AI is to demonstrate the integration of a structured FAQ system and generative AI to build an interactive, intelligent, and user-friendly student assistant chatbot.

## 👩‍💻 Developer

**M. Annie Mary**

Computer Science and Engineering Student

**GitHub:**  
https://github.com/anniemary301007-boop

---

<p align="center">
  <strong>✦ VEXORA AI</strong><br>
  <em>INTELLIGENCE REIMAGINED</em>
</p>
