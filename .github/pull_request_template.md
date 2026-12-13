## Summary

<!-- What does this PR change, and why? Link the task from docs/task-checklist.md or an issue. -->

## Area

- [ ] Backend API / database (Member 3, @Anurag058-jp)
- [ ] ML (`backend/app/ml`, Member 1, @riddimjainrj)
- [ ] RAG / agents (`backend/app/rag`, `backend/app/agents`, Member 2, @Ritwakar)
- [ ] Frontend
- [ ] Infrastructure / CI / docs

## How was this tested?

<!-- Commands you ran and what you observed. Do not claim something works without running it. -->

- [ ] `cd backend && ruff check . && ruff format --check . && pytest`
- [ ] `cd frontend && npm run lint && npm run build`
- [ ] Manually checked (describe):

## Checklist

- [ ] No secrets, credentials or `.env` files committed
- [ ] No datasets or trained model files committed
- [ ] Database changes include an Alembic migration
- [ ] New settings are documented in `.env.example`
- [ ] `docs/task-checklist.md` updated if a task moved
