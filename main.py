"""main.py - Entry point for the Alpha Mini baggage-belt guidance runner.

Baseline (before this change): printed 'Hi, PyCharm'.
Now launches guidance_robot.run() which connects to the robot and starts
the speech-recognition guidance loop.
"""

from guidance_robot import run

if __name__ == '__main__':
    run()
