# 📦 AI-Driven Smart Inventory & Supply Chain Agent

<p align="center">
  <img src="https://img.shields.io/badge/AI-Powered-6C63FF?style=for-the-badge" />
  <img src="https://img.shields.io/badge/React-TypeScript-3178C6?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Python-FastAPI-009688?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Machine_Learning-Enabled-FF9F43?style=for-the-badge" />
</p>

<p align="center">
  <b>Smarter Inventory. Proactive Supply Chains. Intelligent Decisions.</b>
</p>

An AI-driven inventory and supply chain management system that combines demand forecasting, supplier communication analysis, supply chain risk detection and inventory optimization to generate intelligent procurement recommendations.

---

## 🌐 Overview

Traditional inventory systems rely on static reorder thresholds, often resulting in overstocking, stockouts and delayed responses to supplier disruptions.

**Smart Inventory Agent** aims to overcome these challenges through machine learning, supplier intelligence and data-driven inventory optimization.

The system analyses historical sales, predicts future demand, identifies supplier-related risks and generates actionable replenishment recommendations.

## ✨ Key Features

- 📈 **Demand Forecasting** – Predicts future product demand using machine learning.
- 📧 **Supplier Intelligence** – Analyses supplier communications to identify delivery delays and potential disruptions.
- ⚠️ **Supply Chain Risk Detection** – Identifies supplier-related risks and delivery uncertainty.
- 📦 **Inventory Optimization** – Determines safety stock, reorder levels and optimal order quantities.
- 🛒 **Procurement Recommendations** – Generates intelligent product-level restocking suggestions.
- 🔬 **Policy Evaluation** – Compares traditional, forecast-based and supplier-aware inventory strategies.
- 📊 **Interactive Dashboard** – Provides a unified view of inventory, forecasts and supplier activity.

## 🧠 System Architecture

The proposed system is organized around three intelligent components and a central decision-support workflow.

```mermaid
flowchart TD
    A[Historical Sales Data] --> B[Demand Forecasting Agent]
    C[Supplier Communications] --> D[Supplier Email Analysis Agent]
    E[Inventory Data] --> F[Supply Chain Risk Detection Agent]

    B --> G[Decision Support]
    D --> G
    F --> G

    G --> H[Inventory Optimization]
    H --> I[Procurement Recommendations]
    I --> J[SQLite Database]
    J --> K[React Dashboard]
```

## 🛠️ Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| UI & Styling | Tailwind CSS, shadcn/ui |
| Animations | Framer Motion |
| Charts | Recharts |
| Icons | Lucide React |
| Backend | Python, FastAPI |
| Machine Learning | Scikit-learn, Pandas, NumPy |
| Database | SQLite |
| API Communication | REST API |

## 📊 Replenishment Policy Evaluation

The system compares three inventory replenishment strategies:

| Policy | Strategy |
|---|---|
| Policy A | Traditional fixed-threshold replenishment |
| Policy B | Demand forecast-driven replenishment |
| Policy C | Forecast-driven replenishment with supplier risk awareness |

Performance is evaluated using fulfilled demand, stockout days, fill rate, average inventory and total inventory-related costs.

## 🚀 Getting Started

### Prerequisites

Install the following before running the project:

- Python 3.10+
- Node.js 18+
- npm
- Git

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd YOUR_REPOSITORY_NAME
```

### 2. Start the Python backend

Open Terminal 1:

```bash
cd backend

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

uvicorn app.main:app --reload
```

Backend API:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### 3. Start the React frontend

Open Terminal 2 from the project root:

```bash
cd frontend

npm install
npm run dev
```

Frontend:

```text
http://localhost:5173
```

### Windows users

To activate the Python environment:

```bash
.venv\Scripts\activate
```

### 4. Run backend tests

From the project root, with the backend environment activated:

```bash
python -m pytest -v
```

## 📁 Project Structure

```text
AI-Driven-Smart-Inventory/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── requirements.txt
│   └── tests/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   └── types/
│   ├── public/
│   └── package.json
│
├── src/
│   ├── data/
│   ├── forecasting/
│   ├── supplier_risk/
│   ├── optimization/
│   └── simulation/
│
├── experiments/
├── docs/
└── README.md
```

*The structure above is illustrative; adapt it to the actual repository layout.*

## 🔬 Research Objective

The project investigates whether combining demand forecasting with supplier delivery-risk information can improve inventory replenishment decisions compared with traditional fixed-threshold approaches.

The experimental framework evaluates Policies A, B and C under a common demand environment.

## 🔮 Future Enhancements

- Advanced multi-agent orchestration.
- LLM-powered supplier communication analysis.
- External weather and logistics intelligence.
- Automated supplier communication workflows.
- Cloud deployment and scalable integrations.

## 🎓 Project Information

**Project:** AI-Driven Smart Inventory & Supply Chain Agent

**Domain:** Artificial Intelligence, Machine Learning and Supply Chain Management

**Institution:** Sathyabama Institute of Science and Technology

**Project Type:** Final Year Engineering Research Project

---

<p align="center">
  <b>Building smarter and more resilient supply chains through AI.</b>
</p>
