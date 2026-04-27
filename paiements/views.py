from django.db.models import Sum, Max, Value, DecimalField
from django.db.models.functions import Coalesce
from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Paiement, Etudiant
from .serializers import PaiementSerializer, PaiementAggregatedSerializer


# ✅ Vue classique : liste et création de paiements individuels
class PaiementListCreate(generics.ListCreateAPIView):
    serializer_class = PaiementSerializer

    def get_queryset(self):
        queryset = Paiement.objects.all()
        etudiant_id = self.request.query_params.get("etudiant")
        frais_id = self.request.query_params.get("frais")
        if etudiant_id:
            queryset = queryset.filter(etudiant_id=etudiant_id)
        if frais_id:
            queryset = queryset.filter(frais_id=frais_id)
        return queryset


# ✅ Vue classique : détail, modification, suppression d’un paiement individuel
class PaiementDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Paiement.objects.all()
    serializer_class = PaiementSerializer


# ✅ Nouvelle vue : agrégation par étudiant + filière
class PaiementAggregated(APIView):
    def get(self, request):
        etudiants = Etudiant.objects.select_related("filiere")

        results = []
        for e in etudiants:
            paiements = Paiement.objects.filter(etudiant=e, formation=e.filiere)
            paiements_inscription = paiements.filter(paiement_type="INSCRIPTION")
            paiements_formation = paiements.filter(paiement_type="FORMATION")

            montant_paye_total = paiements.aggregate(
                total=Coalesce(
                    Sum("montant_paye"),
                    Value(0, output_field=DecimalField(max_digits=10, decimal_places=2))
                )
            )["total"]

            montant_paye_inscription_total = paiements_inscription.aggregate(
                total=Coalesce(
                    Sum("montant_paye"),
                    Value(0, output_field=DecimalField(max_digits=10, decimal_places=2))
                )
            )["total"]

            montant_paye_formation_total = paiements_formation.aggregate(
                total=Coalesce(
                    Sum("montant_paye"),
                    Value(0, output_field=DecimalField(max_digits=10, decimal_places=2))
                )
            )["total"]

            derniere_date = paiements.aggregate(last=Max("date_paiement"))["last"]

            montant_du_inscription = getattr(e.filiere, "frais_inscription", 0)
            montant_du_formation = getattr(e.filiere, "montant", 0)
            solde_inscription = float(montant_du_inscription) - float(montant_paye_inscription_total)
            solde_formation = float(montant_du_formation) - float(montant_paye_formation_total)
            solde = float(montant_du_inscription + montant_du_formation) - float(montant_paye_total)

            results.append({
                "etudiant": e.id,
                "etudiant_nom": e.nom,
                "formation": e.filiere.id,
                "formation_nom": e.filiere.intitule,
                "montant_du": float(montant_du_inscription + montant_du_formation),
                "montant_paye_total": montant_paye_total,
                "solde_restant": solde,
                "montant_du_inscription": montant_du_inscription,
                "montant_paye_inscription_total": montant_paye_inscription_total,
                "solde_restant_inscription": solde_inscription,
                "montant_du_formation": montant_du_formation,
                "montant_paye_formation_total": montant_paye_formation_total,
                "solde_restant_formation": solde_formation,
                "derniere_date": derniere_date,
            })

        serializer = PaiementAggregatedSerializer(results, many=True)
        return Response(serializer.data)
