.PHONY: test demo audit

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

demo:
	PYTHONPATH=src python -m recsys_reality_check demo --out artifacts/demo.csv

audit: demo
	PYTHONPATH=src python -m recsys_reality_check audit artifacts/demo.csv --out-dir artifacts/report --bootstrap 300
