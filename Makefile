.PHONY: test plan fmt tf-init tf-test

test:
	python3 -m unittest discover -s tests -v

plan:
	python3 -m tiering.cli samples/usage.csv --rates samples/rates.json

fmt:
	cd terraform/environments/dev && terraform fmt -check -recursive ../..

tf-init:
	cd terraform/environments/dev && terraform init -backend=false -input=false

tf-test: tf-init
	cd terraform/environments/dev && terraform test
