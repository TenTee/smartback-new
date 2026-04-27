from rest_framework import serializers
from .models import Paiement

# ✅ Serializer classique (paiement individuel)
class PaiementSerializer(serializers.ModelSerializer):
    etudiant_nom = serializers.CharField(source="etudiant.nom", read_only=True)
    formation_nom = serializers.CharField(source="formation.intitule", read_only=True)
    frais_libelle = serializers.CharField(source="frais.libelle", read_only=True)
    classe_nom = serializers.CharField(source="frais.classe.nom", read_only=True)

    paiement_type = serializers.CharField(read_only=False)

    class Meta:
        model = Paiement
        fields = [
            "id",
            "etudiant",
            "etudiant_nom",
            "formation",
            "formation_nom",
            "frais",
            "frais_libelle",
            "classe_nom",
            "paiement_type",
            "montant_du",
            "montant_paye",
            "solde_restant",
            "moyen_paiement",   # ✅ champ moyen de paiement
            "justificatif",     # ✅ champ justificatif
            "date_paiement",
        ]
        read_only_fields = ["solde_restant", "date_paiement"]
        read_only_fields = ["solde_restant", "date_paiement"]


# ✅ Serializer agrégé (une seule ligne par étudiant/formation)
class PaiementAggregatedSerializer(serializers.Serializer):
    etudiant = serializers.IntegerField()
    etudiant_nom = serializers.CharField()
    formation = serializers.IntegerField()
    formation_nom = serializers.CharField()
    montant_du = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_paye_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    solde_restant = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_du_inscription = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_paye_inscription_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    solde_restant_inscription = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_du_formation = serializers.DecimalField(max_digits=10, decimal_places=2)
    montant_paye_formation_total = serializers.DecimalField(max_digits=10, decimal_places=2)
    solde_restant_formation = serializers.DecimalField(max_digits=10, decimal_places=2)
    derniere_date = serializers.DateTimeField()
