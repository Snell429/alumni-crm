from fastapi import APIRouter
from app.api.v1 import academic, analytics, auth, career, credentials, engagement, excel_io, students, users

router = APIRouter(prefix='/api/v1')
for module in (auth, users, students, academic, credentials, career, engagement, analytics, excel_io):
    router.include_router(module.router)
router.include_router(students.alumni_router)
