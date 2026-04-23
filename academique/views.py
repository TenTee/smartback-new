from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from django.http import HttpResponse
from django.db import transaction
from django.utils.http import content_disposition_header
from django.utils.text import get_valid_filename
from django.utils import timezone
import openpyxl
from openpyxl.styles import Font
import io
import traceback

from etudiants.models import Etudiant, Inscription
from notes.models import Note
from paiements.models import Frais, Paiement
from emploidutemps.models import EmploiDuTemps
from formations.models import Formation, Niveau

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
from .serializers import (
    AcademicEmploiDuTempsSerializer,
    AcademicInscriptionSerializer,
    AcademicNoteSerializer,
    AcademicPaiementSerializer,
    AffectationSerializer,
    AnneeAcademiqueSerializer,
    ClasseSerializer,
    CycleSerializer,
    DomaineSerializer,
    EvaluationSerializer,
    FaculteSerializer,
    FiliereSerializer,
    FraisSerializer,
    SemestreSerializer,
    SpecialiteSerializer,
    PreInscriptionSerializer,
)


class FaculteViewSet(viewsets.ModelViewSet):
    queryset = Faculte.objects.all()
    serializer_class = FaculteSerializer

    @action(detail=True, methods=["get"], url_path="domaines")
    def domaines(self, request, pk=None):
        serializer = DomaineSerializer(self.get_object().domaines.all(), many=True)
        return Response(serializer.data)


class DomaineViewSet(viewsets.ModelViewSet):
    queryset = Domaine.objects.select_related("faculte").all()
    serializer_class = DomaineSerializer

    @action(detail=True, methods=["get"], url_path="filieres")
    def filieres(self, request, pk=None):
        serializer = FiliereSerializer(self.get_object().filieres.all(), many=True)
        return Response(serializer.data)


class FiliereViewSet(viewsets.ModelViewSet):
    queryset = Filiere.objects.select_related("domaine", "formation").all()
    serializer_class = FiliereSerializer

    @action(detail=True, methods=["get"], url_path="specialites")
    def specialites(self, request, pk=None):
        serializer = SpecialiteSerializer(self.get_object().specialites.all(), many=True)
        return Response(serializer.data)


class SpecialiteViewSet(viewsets.ModelViewSet):
    queryset = Specialite.objects.select_related("filiere").all()
    serializer_class = SpecialiteSerializer


class CycleViewSet(viewsets.ModelViewSet):
    queryset = Cycle.objects.select_related("specialite").all()
    serializer_class = CycleSerializer


class AnneeAcademiqueViewSet(viewsets.ModelViewSet):
    queryset = AnneeAcademique.objects.all()
    serializer_class = AnneeAcademiqueSerializer


class ClasseViewSet(viewsets.ModelViewSet):
    queryset = Classe.objects.select_related("specialite", "cycle", "niveau", "annee_academique").prefetch_related("modules")
    serializer_class = ClasseSerializer


class SemestreViewSet(viewsets.ModelViewSet):
    queryset = Semestre.objects.select_related("annee_academique").all()
    serializer_class = SemestreSerializer


class EvaluationViewSet(viewsets.ModelViewSet):
    queryset = Evaluation.objects.select_related("classe", "module", "semestre").all()
    serializer_class = EvaluationSerializer


class AffectationViewSet(viewsets.ModelViewSet):
    queryset = Affectation.objects.select_related("enseignant", "module", "classe").all()
    serializer_class = AffectationSerializer


class AcademicInscriptionViewSet(viewsets.ModelViewSet):
    queryset = Inscription.objects.select_related("etudiant", "classe", "niveau", "annee_academique_ref").all()
    serializer_class = AcademicInscriptionSerializer


class AcademicNoteViewSet(viewsets.ModelViewSet):
    queryset = Note.objects.select_related("etudiant", "evaluation", "classe", "module").all()
    serializer_class = AcademicNoteSerializer

    @action(detail=False, methods=["get"], url_path="par-module")
    def par_module(self, request):
        module_id = request.query_params.get("module_id")
        session = request.query_params.get("session")

        if not module_id or not session:
            return Response({"error": "module_id et session requis"}, status=400)

        notes = (
            Note.objects.filter(module_id=module_id, session=session)
            .select_related("etudiant", "module")
            .order_by("etudiant__nom")
        )

        data = []
        for note in notes:
            data.append({
                "id": note.id,
                "etudiant_id": note.etudiant_id,
                "etudiant_nom": note.etudiant.nom,
                "etudiant_matricule": note.etudiant.matricule,
                "module_id": note.module_id,
                "module_nom": note.module.nom,
                "session": note.session,
                "note_cc": note.note_cc,
                "note_sn": note.note_sn,
                "note_tp": note.note_tp,
                "note_rattrapage": note.note_rattrapage,
                "note_finale": note.note_finale,
                "note_sur_20": float(note.note_finale) if note.note_finale is not None else None,
                "module_has_tp": bool(getattr(note.module, "has_tp", False)),
            })
        return Response(data)

    @action(detail=False, methods=["get"], url_path="par-filiere-niveau")
    def par_filiere_niveau(self, request):
        filiere_id = request.query_params.get("filiere_id")
        session = request.query_params.get("session")

        if not filiere_id or not session:
            return Response({"error": "filiere_id et session requis"}, status=400)

        try:
            formation = Formation.objects.get(pk=filiere_id)
        except Formation.DoesNotExist:
            return Response({"error": "Filière introuvable"}, status=404)

        niveaux = list(Niveau.objects.filter(formation=formation).order_by("id"))
        data = {
            "filiere_id": formation.id,
            "filiere_nom": formation.intitule,
            "session": session,
            "niveaux": [],
        }

        for niveau in niveaux:
            modules = list(niveau.modules.all())
            if not modules:
                modules = list(formation.modules.all())

            inscriptions = (
                Inscription.objects.filter(niveau=niveau, etudiant__filiere=formation)
                .select_related("etudiant")
            )
            etudiants = [i.etudiant for i in inscriptions]

            etudiants_data = []
            for etudiant in etudiants:
                notes = []
                total_coeff = 0
                total_points = 0.0

                for m in modules:
                    note = (
                        Note.objects.filter(etudiant=etudiant, module=m, session=session)
                        .select_related("module")
                        .first()
                    )
                    note_sur_20 = float(note.note_finale) if note and note.note_finale is not None else None
                    coeff = getattr(m, "coefficient", 1) or 1
                    if note_sur_20 is not None:
                        total_coeff += coeff
                        total_points += note_sur_20 * coeff

                    notes.append({
                        "module_id": m.id,
                        "module_nom": m.nom,
                        "module_has_tp": bool(getattr(m, "has_tp", False)),
                        "note_cc": note.note_cc if note else None,
                        "note_sn": note.note_sn if note else None,
                        "note_tp": note.note_tp if note else None,
                        "note_rattrapage": note.note_rattrapage if note else None,
                        "note_finale": note.note_finale if note else None,
                        "note_sur_20": note_sur_20,
                    })

                moyenne_niveau = round(total_points / total_coeff, 2) if total_coeff > 0 else None
                etudiants_data.append({
                    "etudiant_id": etudiant.id,
                    "etudiant_nom": etudiant.nom,
                    "etudiant_matricule": etudiant.matricule,
                    "moyenne_niveau": moyenne_niveau,
                    "notes": notes,
                })

            etudiants_data.sort(key=lambda x: (x["moyenne_niveau"] is None, -(x["moyenne_niveau"] or 0)))
            for idx, e in enumerate(etudiants_data, start=1):
                e["rang"] = idx

            data["niveaux"].append({
                "niveau_id": niveau.id,
                "niveau_nom": niveau.nom,
                "modules": [{"id": m.id, "nom": m.nom, "has_tp": bool(getattr(m, "has_tp", False))} for m in modules],
                "etudiants": etudiants_data,
            })

        return Response(data)

    # ✅ Action v2 pour récupérer les notes d’un étudiant dans tous ses modules (par session)
    @action(detail=True, methods=["get"], url_path="details")
    def details(self, request, pk=None):
        session = request.query_params.get("session")

        if not session:
            return Response({"error": "session requis"}, status=400)

        try:
            etudiant = Etudiant.objects.get(pk=pk)
        except Etudiant.DoesNotExist:
            return Response({"error": "Étudiant introuvable"}, status=404)

        notes = Note.objects.filter(etudiant=etudiant, session=session).select_related("module")

        data = []
        for note in notes:
            data.append({
                "id": note.id,
                "etudiant_id": etudiant.id,
                "session": note.session,
                "module_id": note.module.id,
                "module_nom": note.module.nom,
                "note_cc": note.note_cc,
                "note_sn": note.note_sn,
                "note_tp": note.note_tp,
                "note_rattrapage": note.note_rattrapage,
                "note_finale": note.note_finale,
                "note_sur_20": float(note.note_finale) if note.note_finale is not None else None,
                "module_has_tp": bool(getattr(note.module, "has_tp", False)),
            })

        return Response(data)

    @action(detail=False, methods=["get"], url_path="export-template")
    def export_template(self, request):
        evaluation_id = request.query_params.get("evaluation")
        if not evaluation_id:
            return Response({"error": "evaluation_id is required"}, status=400)
        
        try:
            evaluation = Evaluation.objects.get(pk=evaluation_id)
            inscriptions = Inscription.objects.filter(classe=evaluation.classe).select_related("etudiant")
            
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Saisie des Notes"
            
            # Headers
            headers = ["ID Étudiant", "Matricule", "Nom", "Note (Sur 20)"]
            ws.append(headers)
            
            # Data
            for insc in inscriptions:
                ws.append([
                    insc.etudiant.id,
                    insc.etudiant.matricule,
                    insc.etudiant.nom,
                    "" # Empty note for fill-in
                ])
            
            # Formatting (optional but nice)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            
            output = io.BytesIO()
            wb.save(output)
            output.seek(0)
            
            raw_filename = f"Modele_Notes_{evaluation.classe.nom}_{evaluation.libelle}.xlsx"
            filename = get_valid_filename(raw_filename)
            if not filename.lower().endswith(".xlsx"):
                filename = f"{filename}.xlsx"
            response = HttpResponse(
                output.read(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            response["Content-Disposition"] = content_disposition_header(True, filename)
            return response
            
        except Evaluation.DoesNotExist:
            return Response({"error": "Evaluation not found"}, status=404)
        except Exception as e:
            print(traceback.format_exc())
            return Response({"error": f"Erreur interne: {str(e)}"}, status=500)

    @action(detail=False, methods=["get"], url_path="export-template-niveau")
    def export_template_niveau(self, request):
        """
        Export Excel pour saisie des notes par filière + niveau:
        - Colonnes: ID, Matricule, Nom, puis par module: CC, SN, (TP si has_tp)
        - 1ère ligne = clés techniques (pour import), 2ème ligne = libellés (lisibles)
        """
        filiere_id = request.query_params.get("filiere")
        niveau_id = request.query_params.get("niveau")
        session = request.query_params.get("session")

        if not filiere_id or not niveau_id or not session:
            return Response({"error": "filiere, niveau et session sont requis"}, status=400)

        try:
            formation = Formation.objects.get(pk=filiere_id)
            niveau = Niveau.objects.get(pk=niveau_id, formation=formation)
        except Formation.DoesNotExist:
            return Response({"error": "Filière introuvable"}, status=404)
        except Niveau.DoesNotExist:
            return Response({"error": "Niveau introuvable pour cette filière"}, status=404)

        # Modules: priorité aux modules du niveau, sinon ceux de la formation.
        modules = list(niveau.modules.all())
        if not modules:
            modules = list(formation.modules.all())

        inscriptions = (
            Inscription.objects.filter(niveau=niveau, etudiant__filiere=formation)
            .select_related("etudiant")
            .order_by("etudiant__nom")
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Saisie des Notes"

        # Ligne 1 (technique)
        tech_headers = ["etudiant_id", "matricule", "nom"]
        # Ligne 2 (affichage)
        display_headers = ["ID Étudiant", "Matricule", "Nom"]

        for m in modules:
            tech_headers.extend([f"module_{m.id}_cc", f"module_{m.id}_sn"])
            display_headers.extend([f"{m.nom} - CC", f"{m.nom} - SN"])
            if bool(getattr(m, "has_tp", False)):
                tech_headers.append(f"module_{m.id}_tp")
                display_headers.append(f"{m.nom} - TP")

        ws.append(tech_headers)
        ws.append(display_headers)

        # Gras sur la ligne d'affichage
        for cell in ws[2]:
            cell.font = Font(bold=True)

        # Data à partir de la ligne 3
        for insc in inscriptions:
            ws.append([insc.etudiant.id, insc.etudiant.matricule, insc.etudiant.nom] + ([""] * (len(tech_headers) - 3)))

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        raw_filename = f"Modele_Notes_{formation.intitule}_{niveau.nom}_{session}.xlsx"
        filename = get_valid_filename(raw_filename)
        if not filename.lower().endswith(".xlsx"):
            filename = f"{filename}.xlsx"

        response = HttpResponse(
            output.read(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = content_disposition_header(True, filename)
        return response

    @action(detail=False, methods=["post"], url_path="import-notes")
    def import_notes(self, request):
        evaluation_id = request.data.get("evaluation")
        excel_file = request.FILES.get("file")
        
        if not evaluation_id or not excel_file:
            return Response({"error": "evaluation and file are required"}, status=400)
        
        try:
            evaluation = Evaluation.objects.get(pk=evaluation_id)
            wb = openpyxl.load_workbook(excel_file)
            ws = wb.active
            
            success_count = 0
            errors = []
            
            # Header mapping check
            # Row 1 is headers. Data starts from Row 2.
            for row in ws.iter_rows(min_row=2, values_only=True):
                # Compat: older templates had 5 cols (with Prénom), newer have 4.
                values = list(row)
                if len(values) >= 5:
                    etudiant_id, matricule, nom, _prenom, note_val = values[:5]
                else:
                    etudiant_id, matricule, nom, note_val = (values + [None] * 4)[:4]
                
                if etudiant_id is None:
                    continue
                
                if note_val is None or note_val == "":
                    continue
                
                try:
                    # Update or Create Note
                    # We use note_cc as the target for simplified import
                    note_obj, created = Note.objects.update_or_create(
                        etudiant_id=etudiant_id,
                        evaluation=evaluation,
                        defaults={
                            "module": evaluation.module,
                            "classe": evaluation.classe,
                            "note_cc": float(note_val),
                            "session": evaluation.semestre.nom if evaluation.semestre else "Semestre 1",
                            "annee_academique": evaluation.classe.annee_academique.libelle
                        }
                    )
                    success_count += 1
                except Exception as e:
                    errors.append(f"Erreur étudiant ID {etudiant_id}: {str(e)}")
            
            return Response({
                "message": f"{success_count} notes importées avec succès.",
                "errors": errors
            })
            
        except Evaluation.DoesNotExist:
            return Response({"error": "Evaluation not found"}, status=404)
        except Exception as e:
            print(traceback.format_exc())
            return Response({"error": f"Erreur lors de la lecture du fichier: {str(e)}"}, status=500)

    @action(detail=False, methods=["post"], url_path="import-notes-niveau")
    def import_notes_niveau(self, request):
        """
        Import Excel généré par export_template_niveau.
        Attendu: filiere, niveau, session, file.
        """
        filiere_id = request.data.get("filiere")
        niveau_id = request.data.get("niveau")
        session = request.data.get("session")
        excel_file = request.FILES.get("file")

        if not filiere_id or not niveau_id or not session or not excel_file:
            return Response({"error": "filiere, niveau, session et file sont requis"}, status=400)

        try:
            formation = Formation.objects.get(pk=filiere_id)
            niveau = Niveau.objects.get(pk=niveau_id, formation=formation)
        except Formation.DoesNotExist:
            return Response({"error": "Filière introuvable"}, status=404)
        except Niveau.DoesNotExist:
            return Response({"error": "Niveau introuvable pour cette filière"}, status=404)

        try:
            wb = openpyxl.load_workbook(excel_file)
            ws = wb.active

            # Ligne 1 = headers techniques
            tech_headers = [c.value for c in ws[1]]
            if not tech_headers or tech_headers[:3] != ["etudiant_id", "matricule", "nom"]:
                return Response({"error": "Template invalide (en-têtes techniques manquants)."}, status=400)

            # Mapping colonnes -> (module_id, champ)
            col_map = {}
            for idx, key in enumerate(tech_headers, start=1):
                if not isinstance(key, str):
                    continue
                if key.startswith("module_") and ("_cc" in key or "_sn" in key or "_tp" in key):
                    # module_{id}_{cc|sn|tp}
                    parts = key.split("_")
                    if len(parts) == 3 and parts[1].isdigit():
                        col_map[idx] = (int(parts[1]), parts[2])

            success = 0
            errors = []

            # Data commence ligne 3
            for row in ws.iter_rows(min_row=3, values_only=False):
                etudiant_id = row[0].value
                if etudiant_id in (None, ""):
                    continue

                for col_idx, (module_id, field) in col_map.items():
                    cell = row[col_idx - 1]
                    val = cell.value
                    if val in (None, ""):
                        continue
                    try:
                        note_obj, _created = Note.objects.update_or_create(
                            etudiant_id=int(etudiant_id),
                            module_id=module_id,
                            session=session,
                            defaults={
                                "classe": None,
                                "evaluation": None,
                                "annee_academique": getattr(
                                    AnneeAcademique.objects.filter(est_active=True).order_by("-libelle").first(),
                                    "libelle",
                                    "2024-2025",
                                ),
                                field: float(val),
                            },
                        )
                        # Mettre à jour d'autres champs saisis dans la même ligne (cc/sn/tp)
                        # sans écraser les valeurs déjà présentes via update_or_create ci-dessus.
                        # On re-sauve pour déclencher le calcul automatique de note_finale.
                        note_obj.save()
                        success += 1
                    except Exception as e:
                        errors.append(f"Étudiant {etudiant_id}, module {module_id} ({field}): {str(e)}")

            return Response({
                "message": f"Import terminé. {success} valeurs importées.",
                "errors": errors,
            })
        except Exception as e:
            print(traceback.format_exc())
            return Response({"error": f"Erreur lors de la lecture du fichier: {str(e)}"}, status=500)


class FraisViewSet(viewsets.ModelViewSet):
    queryset = Frais.objects.select_related("classe").all()
    serializer_class = FraisSerializer


class AcademicPaiementViewSet(viewsets.ModelViewSet):
    queryset = Paiement.objects.select_related("etudiant", "formation", "frais", "frais__classe").all()
    serializer_class = AcademicPaiementSerializer


class AcademicEmploiDuTempsViewSet(viewsets.ModelViewSet):
    queryset = EmploiDuTemps.objects.select_related("classe", "formation", "niveau", "module", "formateur").all()
    serializer_class = AcademicEmploiDuTempsSerializer

class PreInscriptionViewSet(viewsets.ModelViewSet):
    queryset = PreInscription.objects.select_related("filiere_souhaitee", "niveau_souhaite").all()
    serializer_class = PreInscriptionSerializer

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        pre = self.get_object()
        with transaction.atomic():
            pre.statut = "APPROUVEE"
            pre.save()
            self._create_etudiant_and_inscription(pre)

        etudiant = Etudiant.objects.filter(email=pre.email).first()
        has_inscription = Inscription.objects.filter(etudiant__email=pre.email).exists()
        return Response({
            "message": "Pré-inscription approuvée et synchronisée.",
            "preinscription_id": pre.id,
            "etudiant_id": etudiant.id if etudiant else None,
            "inscription_created": bool(has_inscription),
        })

    def perform_update(self, serializer):
        """
        Quand une pré-inscription passe à APPROUVEE, on crée automatiquement:
        - un Etudiant (si inexistant, identifié par email)
        - une Inscription pour l'année académique active
        """
        pre = self.get_object()
        with transaction.atomic():
            instance = serializer.save()
            new_status = instance.statut

            # Idempotent: si APPROUVEE, on s'assure que l'étudiant + l'inscription existent.
            if new_status == "APPROUVEE":
                self._create_etudiant_and_inscription(instance)

    def _create_etudiant_and_inscription(self, pre: PreInscription):
        filiere = pre.filiere_souhaitee
        formation = getattr(filiere, "formation", None) if filiere else None
        if not formation:
            raise ValidationError({
                "filiere_souhaitee": "Impossible d'inscrire: la filière choisie n'est pas liée à une formation."
            })

        annee = AnneeAcademique.objects.filter(est_active=True).order_by("-libelle").first()
        annee_libelle = annee.libelle if annee else str(timezone.now().year)

        # Etudiant est unique par email (modèle Etudiant.email unique=True)
        etudiant, created = Etudiant.objects.get_or_create(
            email=pre.email,
            defaults={
                # Le modèle Etudiant n'a pas de champ "prenom" → on concatène dans nom.
                "nom": f"{pre.nom_candidat} {pre.prenom_candidat}".strip(),
                "contact": pre.telephone,
                "filiere": formation,
                "statut": "Inscrit",
            },
        )

        if not created:
            # On met à jour les infos de base si besoin
            changed = False
            full_name = f"{pre.nom_candidat} {pre.prenom_candidat}".strip()
            if full_name and etudiant.nom != full_name:
                etudiant.nom = full_name
                changed = True
            if pre.telephone and etudiant.contact != pre.telephone:
                etudiant.contact = pre.telephone
                changed = True
            if etudiant.filiere_id != formation.id:
                etudiant.filiere = formation
                changed = True
            if etudiant.statut != "Inscrit":
                etudiant.statut = "Inscrit"
                changed = True
            if changed:
                etudiant.save()

        # Inscription: seulement si le niveau est renseigné.
        if pre.niveau_souhaite_id:
            Inscription.objects.get_or_create(
                etudiant=etudiant,
                niveau=pre.niveau_souhaite,
                annee_academique=annee_libelle,
                defaults={
                    "annee_academique_ref": annee,
                    "classe": None,
                },
            )
