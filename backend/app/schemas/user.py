from datetime import datetime
from typing import Annotated, Literal
from pydantic import EmailStr, Field, SecretStr, model_validator
from app.schemas.common import PositiveID, Schema
from app.schemas.student import StudentCreate

Role = Literal['administrateur', 'gestionnaire', 'lecteur', 'alumni']
Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class UserCreate(Schema):
    nom_affichage: Annotated[str, Field(min_length=1, max_length=160)]
    email: Annotated[EmailStr, Field(max_length=150)]
    password: Password
    role: Role
    id_etudiant: PositiveID | None = None
    actif: bool = True

    @model_validator(mode='after')
    def alumni_link(self):
        if self.role == 'alumni' and self.id_etudiant is None:
            raise ValueError('Un compte alumni doit etre lie a un etudiant')
        return self


class UserRead(Schema):
    id_utilisateur: int
    id_etudiant: int | None
    nom_affichage: str
    email: str
    role: Role
    actif: bool
    date_creation: datetime
    changement_password_requis: bool
    invitation_envoyee: datetime | None
    invitation_erreur: bool


class UserUpdate(Schema):
    nom_affichage: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    email: Annotated[EmailStr, Field(max_length=150)] | None = None
    role: Role | None = None
    actif: bool | None = None


class RegistrationProfile(StudentCreate):
    pass


class Register(Schema):
    profil: RegistrationProfile
    password: Password
    id_formation: PositiveID | None = None
    id_promotion: PositiveID | None = None
    enquete: bool = False
    newsletter: bool = False
    charte_lue: bool = False

    @model_validator(mode='after')
    def enrollment_pair(self):
        if (self.id_formation is None) != (self.id_promotion is None):
            raise ValueError('Formation et promotion doivent etre renseignees ensemble')
        return self


class PasswordChange(Schema):
    ancien_password: SecretStr
    nouveau_password: Password


class InvitationAccept(Schema):
    token: Annotated[SecretStr, Field(min_length=40, max_length=128)]
    nouveau_password: Password


class Token(Schema):
    access_token: str
    token_type: str = 'bearer'
