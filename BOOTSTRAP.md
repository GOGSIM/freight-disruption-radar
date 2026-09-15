# Bootstrap Pack

Этот набор предназначен для первого PR `chore(repo): bootstrap monorepo`.

Перед merge:

1. GitHub owner и CODEOWNERS заполнены: `GOGSIM`, `@depressedk1dd17`, `@Konsave1`, `@GOGSIM`.
2. Проверьте `.env.example`; не коммитьте `.env`.
3. Выполните `docker compose up -d db` и `docker compose ps`.
4. Убедитесь, что `data/sample/dev-mini` и `contracts/examples` закоммичены.
5. После merge №1/№2/№3 создают свои первые feature branches по README Week 0.

Этот pack специально не реализует предметную бизнес-логику: C++ graph, FastAPI, ETL, ML и React skeletons должны появиться как отдельные reviewable PR/Issues согласно ownership.
