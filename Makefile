.PHONY: demo sweep test gate gate-strict gate-clean queue data docker

demo: ## the page-confidence threshold vs this gate, side by side
	@python3 -m rubric_grading_gate.demo

sweep: ## regenerate the threshold-sensitivity tables in the README
	@python3 -m rubric_grading_gate.sweep

test: ## run the grading tests
	@python3 -m pytest -q

gate: ## run the gate on the classroom batch (exits non-zero = held for review)
	@python3 -m rubric_grading_gate.run --rubric data/rubric.json \
		--responses data/responses.json --key data/key.json

gate-strict: ## the same batch with the two flags the ablation rejected
	@python3 -m rubric_grading_gate.run --rubric data/rubric.json \
		--responses data/responses.json --key data/key.json --strict

gate-clean: ## the no-false-alarms case: a clean batch must exit 0
	@python3 -m rubric_grading_gate.run --rubric data/rubric.json \
		--responses data/responses_clean.json --key data/key_clean.json

queue: ## write the teacher review queue to queue.json
	@python3 -m rubric_grading_gate.run --rubric data/rubric.json \
		--responses data/responses.json --key data/key.json --queue queue.json || true

data: ## regenerate the fixtures (deterministic)
	@python3 scripts/make_data.py

docker: ## build + run the offline demo in a container
	@docker compose up --build
