FROM python:3.11-slim
WORKDIR /app
COPY . /app
# No pip install: the demo and the gate are standard library only.
CMD ["python", "-m", "rubric_grading_gate.demo"]
