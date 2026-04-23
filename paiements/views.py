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

            montant_paye_total = paiements.aggregate(
                total=Coalesce(
                    Sum("montant_paye"),
                    Value(0, output_field=DecimalField(max_digits=10, decimal_places=2))
                )
            )["total"]

            derniere_date = paiements.aggregate(last=Max("date_paiement"))["last"]

            solde = float(e.filiere.montant) - float(montant_paye_total)

            results.append({
                "etudiant": e.id,
                "etudiant_nom": e.nom,
                "formation": e.filiere.id,
                "formation_nom": e.filiere.intitule,
                "montant_du": e.filiere.montant,
                "montant_paye_total": montant_paye_total,
                "solde_restant": solde,
                "derniere_date": derniere_date,
            })

        serializer = PaiementAggregatedSerializer(results, many=True)
        return Response(serializer.data)
