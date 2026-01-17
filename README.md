# Movement Matcher - Valorant A/D Strafe Visualizer

Real-time keyboard and mouse input visualizer for analyzing A/D strafing timing and click patterns in Valorant.

## Features

- High-precision A/D key and left mouse click capture with microsecond timestamps
- Infinite-scrolling timeline with three lanes:
  - **A key** (orange)
  - **D key** (blue)
  - **Left mouse click** (crimson)
- Real-time metrics: clean switch %, avg hold times, gap/overlap analysis
- 60fps rendering with automatic data pruning
- Dark theme with grid and time markers

## Requirements

- Python 3.11 or higher
- Windows (keyboard/mouse libraries may require admin privileges for global hooks)

## Setup

1. **Create and activate virtual environment:**

```bash
# Create venv
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (Git Bash on Windows)
source .venv/Scripts/activate
```

2. **Install dependencies:**

```bash
pip install -r requirements.txt
```

## Running

```bash
# Ensure venv is activated
python main.py
```

**Note:** On Windows, the keyboard and mouse libraries may require administrator privileges for global capture. If you encounter permission errors:

- Run terminal/IDE as administrator, OR
- The app will fall back to Qt-based input (requires app window focus)

## Usage

1. Click **Start** to begin recording
2. Press A and D keys to practice strafing, click left mouse button to shoot
3. Watch real-time visualization and metrics in the HUD
4. Click **Stop** to pause, **Reset** to clear data

## Metrics

- **Clean Switch %**: Percentage of A↔D switches within optimal timing windows
- **Avg Hold**: Average duration A/D keys are held
- **Avg Gap**: Average time between releasing one key and pressing the other
- **Avg Overlap**: Average time both keys held simultaneously during switches

### Default Thresholds (Valorant-optimized)

- Clean overlap: ≤5ms
- Clean gap: ≤25ms
