# Secure AI-Powered Meal Planning Micro-App

A secure, efficient, and accessible Python micro-app for generating daily meal plans based on a strict budget, ingredient exclusions, and dietary preferences.

---

## Features

1. **Input Sanitization**: Strictly validates all user inputs using an alphanumeric whitelist regex pattern to prevent Command Injection, SQL Injection (SQLi), and Cross-Site Scripting (XSS).
2. **Local In-Memory Caching**: Implements localized in-memory cache to save compute and eliminate excessive API calls. Stored data is ephemeral and does not touch disk unless persistence is explicitly requested, satisfying strict data privacy constraints.
3. **Budget Analysis**: Gracefully handles zero/negative budgets and flags impossible budgets ($1/day) as errors. Prioritizes low-cost healthy staples and automates smart substitutions when budget limits are exceeded.
4. **Accessibility Focused**: Generates structured JSON output with screen-reader friendly verbose and descriptive keys.

---

## Installation & Setup

1. Clone or copy the files into your local environment directory (`meal_planner`).
2. Verify you have Python 3.8+ installed:
   ```bash
   python3 --version
   ```

---

## Running the Micro-App

You can run the micro-app interactively from the command line:

```bash
python3 meal_planner/app.py
```

Provide the inputs in the prompt:
- **Daily Budget**: e.g., `12.50`
- **Ingredients to Avoid**: e.g., `salmon, peanuts`

---

## Running the Unit Tests

The test suite covers:
- Zero and negative budget error states.
- Under-budget substitutions.
- Input validation sanitization checks for malicious scripts and SQL strings.
- Local memory caching hits.

To run all unit tests:

```bash
python3 -m unittest meal_planner/tests.py
```

---

## Security Audit Guide

To run a security audit on this micro-app, execute the following steps:

### 1. Static Application Security Testing (SAST) with Bandit
[Bandit](https://github.com/PyCQA/bandit) is a tool designed to find common security issues in Python code.

1. Install `bandit` using pip:
   ```bash
   pip install bandit
   ```
2. Run `bandit` on the micro-app folder:
   ```bash
   bandit -r meal_planner/
   ```
3. Verify that zero security alerts/vulnerabilities are detected.

### 2. Manual Source Code Security Audit Checklist

Review the codebase against the following security guidelines:

* **Command Injection Check**: Scan `app.py` for standard command execution interfaces (`os.system`, `subprocess.Popen`, `os.popen`, `eval`, or `exec`). Ensure none are used.
* **SQL Injection / Script Injection Check**: Audit the `InputSanitizer.sanitize_text` and `InputSanitizer.sanitize_budget` methods. Ensure any characters outside `[a-zA-Z0-9\s\-_,]` are strictly rejected via the whitelist regex validation pattern.
* **Data Privacy / Persistence Check**: Ensure `LocalRecipeCache` stores data in memory by default. Verify no log files, SQLite DBs, or text files holding user-input criteria are created on disk unless the `persist_to_disk=True` parameter is explicitly enabled.
