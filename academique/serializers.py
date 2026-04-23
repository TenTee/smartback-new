from rest_framework import serializers

from etudiants.models import Etudiant, Inscription
from notes.models import Note
from paiements.models import Frais, Paiement
from emploidutemps.models import EmploiDuTemps

from .models import (
    Affectation,
    AnneeAcademique,
    Classe,
    Cycle,
    Domaine,
    Evaluation,
    Faculte,
    Filiere,
    Semestre,
    Specialite,
    PreInscription,
)


class FaculteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Faculte
        fields = "__all__"


class DomaineSerializer(serializers.ModelSerializer):
    faculte_nom = serializers.CharField(source="faculte.nom", read_only=True)

    class Meta:
        model = Domaine
        fields = "__all__"


class FiliereSerializer(serializers.ModelSerializer):
    domaine_nom = serializers.CharField(source="domaine.nom", read_only=True)
    formation_id = serializers.IntegerField(source="formation.id", read_only=True)
    formation_nom = serializers.CharField(source="formation.intitule", read_only=True)

    class Meta:
        model = Filiere
        fields = "__all__"


class SpecialiteSerializer(serializers.ModelSerializer):
    filiere_nom = serializers.CharField(source="filiere.nom", read_only=True)

    class Meta:
        model = Specialite
        fields = "__all__"


class CycleSerializer(serializers.ModelSerializer):
    specialite_nom = serializers.CharField(source="specialite.nom", read_only=True)

    class Meta:
        model = Cycle
        fields = "__all__"


class AnneeAcademiqueSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnneeAcademique
        fields = "__all__"


class ClasseSerializer(serializers.ModelSerializer):
    specialite_nom = serializers.CharField(source="specialite.nom", read_only=True)
    cycle_nom = serializers.CharField(source="cycle.nom", read_only=True)
    niveau_nom = serializers.CharField(source="niveau.nom", read_only=True)
    annee_academique_libelle = serializers.CharField(source="annee_academique.libelle", read_only=True)
    modules_details = serializers.SerializerMethodField()

    class Meta:
        model = Classe
        fields = "__all__"
        read_only_fields = ["nom", "created_at", "updated_at"]

    def get_modules_details(self, obj):
        return [{"id": module.id, "nom": module.nom} for module in obj.modules.all()]


class SemestreSerializer(serializers.ModelSerializer):
    annee_academique_libelle = serializers.CharField(source="annee_academique.libelle", read_only=True)

    class Meta:
        model = Semestre
        fields = "__all__"


class EvaluationSerializer(serializers.ModelSerializer):
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)
    module_nom = serializers.CharField(source="module.nom", read_only=True)
    semestre_nom = serializers.CharField(source="semestre.nom", read_only=True)

    class Meta:
        model = Evaluation
        fields = "__all__"


class AffectationSerializer(serializers.ModelSerializer):
    enseignant_nom = serializers.CharField(source="enseignant.nom", read_only=True)
    module_nom = serializers.CharField(source="module.nom", read_only=True)
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)

    class Meta:
        model = Affectation
        fields = "__all__"


class AcademicInscriptionSerializer(serializers.ModelSerializer):
    etudiant_nom = serializers.CharField(source="etudiant.nom", read_only=True)
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)
    annee_academique_libelle = serializers.CharField(source="annee_academique_ref.libelle", read_only=True)
    niveau_nom = serializers.CharField(source="niveau.nom", read_only=True)

    class Meta:
        model = Inscription
        fields = [
            "id",
            "etudiant",
            "etudiant_nom",
            "classe",
            "classe_nom",
            "niveau",
            "niveau_nom",
            "annee_academique",
            "annee_academique_ref",
            "annee_academique_libelle",
            "date_inscription",
        ]


class AcademicNoteSerializer(serializers.ModelSerializer):
    etudiant_nom = serializers.CharField(source="etudiant.nom", read_only=True)
    evaluation_nom = serializers.CharField(source="evaluation.libelle", read_only=True)
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)
    module_nom = serializers.CharField(source="module.nom", read_only=True)

    class Meta:
        model = Note
        fields = "__all__"


class FraisSerializer(serializers.ModelSerializer):
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)

    class Meta:
        model = Frais
        fields = "__all__"


class AcademicPaiementSerializer(serializers.ModelSerializer):
    etudiant_nom = serializers.CharField(source="etudiant.nom", read_only=True)
    frais_libelle = serializers.CharField(source="frais.libelle", read_only=True)
    classe_nom = serializers.CharField(source="frais.classe.nom", read_only=True)

    class Meta:
        model = Paiement
        fields = "__all__"


class AcademicEmploiDuTempsSerializer(serializers.ModelSerializer):
    classe_nom = serializers.CharField(source="classe.nom", read_only=True)
    module_nom = serializers.CharField(source="module.nom", read_only=True)
    formateur_nom = serializers.CharField(source="formateur.nom", read_only=True)

    class Meta:
        model = EmploiDuTemps
        fields = "__all__"


class PreInscriptionSerializer(serializers.ModelSerializer):
    filiere_souhaitee_nom = serializers.CharField(source="filiere_souhaitee.nom", read_only=True)
    niveau_souhaite_nom = serializers.CharField(source="niveau_souhaite.nom", read_only=True)

    class Meta:
        model = PreInscription
        fields = "__all__"

