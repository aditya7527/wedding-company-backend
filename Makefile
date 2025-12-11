run:
\tuvicorn app.main:app --reload

test:
\tpytest -q

lint:
\truff check .

