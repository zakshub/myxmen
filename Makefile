.PHONY: init seed-demo serve start stop status doctor build test check backup

init:
	./scripts/myxmen.sh init

seed-demo:
	./scripts/myxmen.sh seed-demo

serve:
	./scripts/myxmen.sh start

start:
	./scripts/myxmen.sh start-bg

stop:
	./scripts/myxmen.sh stop

status:
	./scripts/myxmen.sh status

doctor:
	./scripts/myxmen.sh doctor

build:
	./scripts/build.sh

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -p "test_*.py" -v

check:
	./scripts/check.sh

backup:
	./scripts/backup.sh
