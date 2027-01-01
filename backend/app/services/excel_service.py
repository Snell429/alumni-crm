from datetime import date
import csv
import unicodedata
from io import BytesIO
from io import StringIO
from zipfile import BadZipFile, ZipFile
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError, field_validator, model_validator
from sqlalchemy.exc import DBAPIError
from sqlalchemy import func, select

from app.api.helpers import commit
from app.models import Alumni, Diplome, Etudiant, Formation, Inscription, ObtentionDiplome, Promotion
from app.schemas.common import PositiveID
from app.schemas.student import StudentCreate
from app.schemas.academic import FormationCreate, PromotionCreate
from app.schemas.credential import DiplomaCreate
from app.services.matricule_service import generate_matricule, lock_matricules, validate_matricule
from app.services.import_profile_service import PROFILE_HEADERS, ProfileImport, save_profile
from app.services.student_account_service import ensure_student_account

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 5000
HEADERS = ['matricule', 'nom', 'prenom', 'email', 'telephone', 'etablissement_origine',
           'diplome_anterieur', 'date_inscription', 'statut', 'id_formation', 'id_promotion', 'date_debut',
           'formation', 'niveau', 'promotion', 'id_diplome', 'intitule_diplome', 'date_obtention', 'mention', 'date_passage_alumni']
HEADERS += PROFILE_HEADERS


def csv_to_xlsx(content):
    try:
        source = content.decode('utf-8-sig')
        dialect = csv.Sniffer().sniff(source[:4096], delimiters=';,\t')
        rows = csv.reader(StringIO(source), dialect)
        workbook = Workbook()
        try:
            for number, row in enumerate(rows, start=1):
                if number > MAX_ROWS + 1:
                    raise HTTPException(413, f'Limite de {MAX_ROWS} lignes depassee')
                if len(row) > len(HEADERS) + 2 or any(len(value) > 32767 for value in row):
                    raise HTTPException(422, 'Ligne CSV trop volumineuse')
                workbook.active.append(row)
            data = BytesIO()
            workbook.save(data)
            return data.getvalue()
        finally:
            workbook.close()
    except (UnicodeDecodeError, csv.Error):
        raise HTTPException(422, 'CSV UTF-8 attendu, separe par point-virgule, virgule ou tabulation') from None


def admission_references(db, row, create_references=False):
    row = dict(row)
    legacy = bool(row.get('formation') or row.get('promotion'))
    name = row.pop('formation', None)
    year = row.pop('promotion', None)
    level = row.pop('niveau', None)
    diploma_title = row.pop('intitule_diplome', None)
    if name:
        matches = db.scalars(select(Formation.id_formation).where(func.lower(Formation.nom) == str(name).strip().lower())).all()
        if not matches and create_references:
            data = FormationCreate(nom=name, niveau=level)
            formation = Formation(**data.model_dump())
            db.add(formation)
            db.flush()
            matches = [formation.id_formation]
        if len(matches) != 1 or (row.get('id_formation') and int(row['id_formation']) != matches[0]):
            raise ValueError('Formation absente, ambigue ou incoherente ; utilisez id_formation')
        row['id_formation'] = matches[0]
    if year:
        year = PromotionCreate(annee=int(year)).annee
        promotion = db.scalar(select(Promotion.id_promotion).where(Promotion.annee == int(year)))
        if promotion is None and create_references:
            record = Promotion(annee=year)
            db.add(record)
            db.flush()
            promotion = record.id_promotion
        if promotion is None or (row.get('id_promotion') and int(row['id_promotion']) != promotion):
            raise ValueError('Promotion absente ou incoherente')
        row['id_promotion'] = promotion
    if legacy:
        row.setdefault('date_debut', row.get('date_inscription') or date.today())
    if diploma_title:
        matches = db.scalars(select(Diplome.id_diplome).where(Diplome.id_formation == row.get('id_formation'),
            func.lower(Diplome.intitule) == str(diploma_title).strip().lower())).all()
        if not matches and create_references:
            data = DiplomaCreate(id_formation=row.get('id_formation'), intitule=diploma_title)
            diploma = Diplome(**data.model_dump())
            db.add(diploma)
            db.flush()
            matches = [diploma.id_diplome]
        if len(matches) != 1 or (row.get('id_diplome') and int(row['id_diplome']) != matches[0]):
            raise ValueError('Diplome absent ou ambigu ; activez la creation des referentiels ou utilisez id_diplome')
        row['id_diplome'] = matches[0]
    return row


class AdmissionRow(StudentCreate, ProfileImport):
    id_formation: PositiveID | None = None
    id_promotion: PositiveID | None = None
    date_debut: date | None = None
    id_diplome: PositiveID | None = None
    date_obtention: date | None = None
    mention: str | None = None
    date_passage_alumni: date | None = None

    @field_validator('statut', mode='before')
    @classmethod
    def normalize_status(cls, value):
        if isinstance(value, str):
            return unicodedata.normalize('NFKD', value.strip().lower()).encode('ascii', 'ignore').decode('ascii')
        return value

    @model_validator(mode='after')
    def admission(self):
        if self.matricule:
            validate_matricule(self.matricule, self.date_inscription)
        fields = [self.id_formation, self.id_promotion, self.date_debut]
        if any(v is not None for v in fields) and not all(v is not None for v in fields):
            raise ValueError('id_formation, id_promotion et date_debut sont requis ensemble')
        graduated = self.statut in ('diplome', 'alumni')
        if graduated and (not all(v is not None for v in fields) or not self.id_diplome or not self.date_obtention):
            raise ValueError('Un diplome/alumni exige formation, promotion, debut, diplome et date_obtention')
        if self.date_obtention and (not graduated or self.date_obtention > date.today() or (self.date_debut and self.date_obtention < self.date_debut)):
            raise ValueError('Statut ou date d obtention incoherent')
        if self.date_passage_alumni and (self.statut != 'alumni' or self.date_passage_alumni > date.today()
                                       or not self.date_obtention or self.date_passage_alumni < self.date_obtention):
            raise ValueError('Date de passage alumni incoherente')
        if self.mention and len(self.mention) > 30:
            raise ValueError('Mention limitee a 30 caracteres')
        return self


def save_admission(db, payload, update_existing):
    student = db.scalar(select(Etudiant).where(func.lower(Etudiant.email) == str(payload.email).lower()).with_for_update())
    existing = student is not None
    if existing and not update_existing:
        raise ValueError('Email deja present : activez la mise a jour des profils existants')
    if existing:
        has_alumni = db.get(Alumni, student.id_etudiant) is not None
        has_degree = db.scalar(select(ObtentionDiplome.id_diplome).where(ObtentionDiplome.id_etudiant == student.id_etudiant).limit(1)) is not None
        if (has_alumni and payload.statut != 'alumni') or (has_degree and payload.statut not in ('diplome', 'alumni')):
            raise ValueError('Le fichier ne peut pas retirer un diplome ou un profil alumni existant')
    matricule = payload.matricule
    if not matricule and existing:
        try:
            matricule = validate_matricule(student.matricule, payload.date_inscription)
        except ValueError:
            pass
    if not matricule:
        matricule = generate_matricule(db, payload.date_inscription)
    owner = db.scalar(select(Etudiant.id_etudiant).where(Etudiant.matricule == matricule))
    if owner is not None and (not existing or owner != student.id_etudiant):
        raise ValueError('Matricule deja attribue a un autre profil')
    data = {field: getattr(payload, field) for field in StudentCreate.model_fields}
    data['matricule'] = matricule
    if student is None:
        student = Etudiant(**data)
        db.add(student)
    else:
        for field, value in data.items():
            setattr(student, field, value)
    db.flush()
    if payload.id_formation:
        if db.get(Formation, payload.id_formation) is None or db.get(Promotion, payload.id_promotion) is None:
            raise ValueError('Formation ou promotion inexistante')
        enrollment = db.scalar(select(Inscription).where(Inscription.id_etudiant == student.id_etudiant,
            Inscription.id_formation == payload.id_formation, Inscription.id_promotion == payload.id_promotion))
        if enrollment is None:
            enrollment = Inscription(id_etudiant=student.id_etudiant, id_formation=payload.id_formation, id_promotion=payload.id_promotion)
            db.add(enrollment)
        enrollment.date_debut = payload.date_debut
        enrollment.date_fin = payload.date_obtention
        enrollment.statut = 'terminee' if payload.statut in ('diplome', 'alumni') else 'abandonnee' if payload.statut == 'abandon' else 'en_cours'
        db.flush()
    if payload.statut in ('diplome', 'alumni'):
        diploma = db.get(Diplome, payload.id_diplome)
        if diploma is None or diploma.id_formation != payload.id_formation:
            raise ValueError('Le diplome ne correspond pas a la formation')
        award = db.get(ObtentionDiplome, (student.id_etudiant, payload.id_diplome))
        if award is None:
            award = ObtentionDiplome(id_etudiant=student.id_etudiant, id_diplome=payload.id_diplome)
            db.add(award)
        award.date_obtention, award.mention = payload.date_obtention, payload.mention
    if payload.statut == 'alumni':
        alumni = db.get(Alumni, student.id_etudiant)
        if alumni is None:
            alumni = Alumni(id_etudiant=student.id_etudiant)
            db.add(alumni)
        alumni.date_passage_alumni = payload.date_passage_alumni or payload.date_obtention
    db.flush()
    return existing, student


def workbook_bytes(headers, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Etudiants'
    ws.append(headers)
    for row in rows:
        safe = []
        for value in row:
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
                value = "'" + value
            safe.append(value)
        ws.append(safe)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    data = BytesIO()
    wb.save(data)
    wb.close()
    return data.getvalue()


def import_admissions(db, content, dry_run, update_existing=False, create_references=False):
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 50 * 1024 * 1024 or len(archive.infolist()) > 1000:
                raise HTTPException(413, 'Classeur decompresse trop volumineux')
        wb = load_workbook(BytesIO(content), read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, InvalidFileException, KeyError, ValueError, OSError, ParseError, DefusedXmlException):
        raise HTTPException(422, 'Fichier XLSX invalide') from None
    errors = []
    count = 0
    created = updated = 0
    credentials = []
    associations = dict.fromkeys(('experiences', 'certifications', 'consentements', 'sollicitations'), 0)
    seen_emails, seen_matricules = set(), set()
    try:
        if len(wb.worksheets) != 1:
            raise HTTPException(422, 'Un seul onglet est accepte')
        ws = wb.active
        ws.reset_dimensions()
        rows = ws.iter_rows()
        first = next(rows, None)
        headers = [str(c.value).strip().lower() if c.value is not None else '' for c in first] if first else []
        if not headers or len(headers) != len(set(headers)) or any(h not in HEADERS + ['formation', 'promotion'] for h in headers):
            raise HTTPException(422, 'En-tetes absents, dupliques ou inconnus : utilisez le modele Excel')
        if not {'nom', 'prenom', 'email'}.issubset(headers):
            raise HTTPException(422, 'Colonnes requises : nom, prenom, email ; matricule facultatif')
        lock_matricules(db)
        for number, cells in enumerate(rows, start=2):
            if number > MAX_ROWS + 1:
                raise HTTPException(413, f'Limite de {MAX_ROWS} lignes depassee')
            if all(c.value is None for c in cells):
                continue
            count += 1
            if any(c.data_type == 'f' for c in cells) or len(cells) > len(headers):
                errors.append({'ligne': number, 'message': 'Formule ou colonne supplementaire interdite'})
                continue
            row = {h: c.value for h, c in zip(headers, cells) if c.value is not None}
            try:
                with db.begin_nested():
                    payload = AdmissionRow.model_validate(admission_references(db, row, create_references))
                    email = str(payload.email).lower()
                    if email in seen_emails or (payload.matricule and payload.matricule in seen_matricules):
                        raise ValueError('Email ou matricule duplique dans le fichier')
                    seen_emails.add(email)
                    if payload.matricule:
                        seen_matricules.add(payload.matricule)
                    existed, student = save_admission(db, payload, update_existing)
                    details = save_profile(db, student, payload, create_references)
                    access = ensure_student_account(db, student)
                    if access:
                        credentials.append(access)
                    updated += int(existed)
                    created += int(not existed)
                    for field, value in details.items():
                        associations[field] += value
            except ValidationError as error:
                errors.append({'ligne': number, 'message': '; '.join('.'.join(map(str, e['loc'])) + ': ' + e['msg'] for e in error.errors())})
            except ValueError as error:
                errors.append({'ligne': number, 'message': str(error)})
            except TypeError:
                errors.append({'ligne': number, 'message': 'Valeur de reference invalide'})
            except DBAPIError as error:
                code = getattr(error.orig, 'sqlstate', None)
                if code not in {'23505', '23503', '23514', '23502', '22001'}:
                    raise HTTPException(503, 'Base de donnees indisponible pendant l import') from None
                errors.append({'ligne': number, 'message': 'Doublon, reference absente ou contrainte non respectee'})
        if errors or dry_run:
            db.rollback()
        else:
            commit(db)
        return {'simulation': dry_run, 'lignes_lues': count, 'lignes_valides': count - len(errors),
                'importes': count if not errors and not dry_run else 0, 'erreurs': errors,
                'prevus_creation': created, 'prevus_mise_a_jour': updated,
                'crees': created if not errors and not dry_run else 0, 'mis_a_jour': updated if not errors and not dry_run else 0,
                'associations_prevues': associations,
                'comptes_prevus': len(credentials),
                'acces_crees': credentials if not errors and not dry_run else [],
                'mode': 'atomique : aucune ligne importee si une erreur existe'}
    except (ParseError, DefusedXmlException):
        db.rollback()
        raise HTTPException(422, 'XML invalide dans le classeur') from None
    except Exception:
        db.rollback()
        raise
    finally:
        wb.close()
