from fastapi import APIRouter, File, HTTPException, Query, UploadFile, BackgroundTasks
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, Db, READERS, STAFF, require_roles
from app.services.excel_service import HEADERS, MAX_BYTES, csv_to_xlsx, import_admissions, workbook_bytes
from app.services.student_queries import students_query
from app.services.invitation_service import queue_invitations

router = APIRouter(prefix='/excel', tags=['Import et export Excel'])
MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def download(data, name):
    return Response(data, media_type=MIME, headers={'Content-Disposition': f'attachment; filename="{name}"'})


@router.get('/template')
def template(user: CurrentUser):
    require_roles(user, STAFF)
    return download(workbook_bytes(HEADERS, []), 'modele_admissions.xlsx')


@router.post('/import')
async def import_file(db: Db, user: CurrentUser, response: Response, background: BackgroundTasks, file: UploadFile = File(...), dry_run: bool = True,
                      update_existing: bool = False, create_references: bool = False):
    require_roles(user, STAFF)
    response.headers['Cache-Control'] = 'no-store'
    try:
        if not file.filename or not file.filename.lower().endswith(('.xlsx', '.csv')):
            raise HTTPException(422, 'Format attendu : .xlsx ou .csv UTF-8')
        content = await file.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise HTTPException(413, 'Taille maximale : 5 Mo')
        if file.filename.lower().endswith('.csv'):
            content = await run_in_threadpool(csv_to_xlsx, content)
        result = await run_in_threadpool(import_admissions, db, content, dry_run, update_existing, create_references)
        result['invitation'] = queue_invitations(background, result['acces_crees'])
        return result
    finally:
        await file.close()


@router.get('/export')
def export_students(db: Db, user: CurrentUser, q: str | None = Query(None, max_length=150),
                    id_promotion: int | None = Query(None, gt=0), secteur: str | None = None,
                    id_entreprise: int | None = Query(None, gt=0), statut: str | None = None,
                    alumni_only: bool = False):
    require_roles(user, READERS)
    stmt = students_query(q, id_promotion, secteur, id_entreprise, statut, alumni_only)
    records = db.scalars(stmt.order_by('id_etudiant').limit(10001)).all()
    if len(records) > 10000:
        raise HTTPException(413, 'Export limite a 10000 profils : ajoutez des filtres')
    fields = ['id_etudiant'] + HEADERS[:9]
    rows = [[getattr(record, field) for field in fields] for record in records]
    return download(workbook_bytes(fields, rows), 'annuaire.xlsx')
