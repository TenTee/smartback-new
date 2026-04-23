# formations/views.py
from rest_framework import generics
from .models import Formation, Niveau
from .serializers import FormationSerializer, NiveauSerializer

class FormationListCreateView(generics.ListCreateAPIView):
    queryset = Formation.objects.all()
    serializer_class = FormationSerializer

class FormationRetrieveUpdateDeleteView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Formation.objects.all()
    serializer_class = FormationSerializer

class NiveauListCreateView(generics.ListCreateAPIView):
    queryset = Niveau.objects.all()
    serializer_class = NiveauSerializer

class NiveauRetrieveUpdateView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Niveau.objects.all()
    serializer_class = NiveauSerializer