# Habit Tracker

Terminal-based daily habit tracker with Rich UI.

## Install

```bash
pip install -e .
```

## Usage

```bash
habits add Exercise --desc "30 min workout" --tags "health,fitness"
habits checkin Exercise --note "Did pushups"
habits list
habits calendar Exercise
habits stats
habits edit Exercise --desc "45 min workout"
habits delete Exercise
habits export --output my_habits.csv
```

### Quick start with demo data

```bash
habits demo
habits list
habits stats
habits calendar Exercise
```
