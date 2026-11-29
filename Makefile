.PHONY: all check install
all: quarantine
quarantine: build.py $(wildcard src/*.py)
	python3 -I build.py
check: quarantine
	python3 -m compileall -q src tests
	python3 -m tabnanny src tests
	python3 -m unittest discover -s tests -v
install: quarantine
	install -Dm755 quarantine "$(HOME)/.local/bin/quarantine"
