from django.db import models
from etudiants.models import Etudiant
from formations.models import Formation
from decimal import Decimal


class Frais(models.Model):
    classe = models.ForeignKey(
        "academique.Classe",
        on_delete=models.CASCADE,
        related_name="frais",
    )
    libelle = models.CharField(max_length=150)
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    obligatoire = models.BooleanField(default=True)
    date_echeance = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["classe", "libelle"], name="unique_frais_per_class_label"),
        ]
        ordering = ["classe__nom", "libelle"]

    def __str__(self):
        return f"{self.libelle} - {self.classe.nom}"

class Paiement(models.Model):
    etudiant = models.ForeignKey(
        Etudiant,
        on_delete=models.CASCADE,
        related_name="paiements",
        null=True,
    )
    formation = models.ForeignKey(
        Formation,
        on_delete=models.CASCADE,
        related_name="paiements",
        editable=False
    )
    frais = models.ForeignKey(
        Frais,
        on_delete=models.SET_NULL,
        related_name="paiements",
        null=True,
        blank=True,
    )

    TYPE_CHOICES = [
        ("FORMATION", "Frais de formation"),
        ("INSCRIPTION", "Frais d'inscription"),
    ]
    paiement_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default="FORMATION",
        help_text="Type de paiement pour distinguer frais de formation et frais d'inscription",
    )

    # ✅ montant_du peut être NULL à partir du 2ème paiement
    montant_du = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
        null=True,
        blank=True
    )
    montant_paye = models.DecimalField(max_digits=10, decimal_places=2)
    solde_restant = models.DecimalField(max_digits=10, decimal_places=2,null=True,blank=True,
 editable=False)

    MOYENS = [
        ("cash", "Cash"),
        ("mobile_money", "Mobile Money"),
        ("orange_money", "Orange Money"),
        ("virement", "Virement bancaire"),
        ("cheque", "Chèque"),
    ]
    moyen_paiement = models.CharField(
        max_length=50,
        choices=MOYENS,
        null=True,
        blank=True
    )

    justificatif = models.FileField(
        upload_to="paiements/justificatifs/",
        null=True,
        blank=True,
        help_text="Importer une photo ou un PDF comme preuve du paiement"
    )

    date_paiement = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # formation = filière de l’étudiant
        if self.etudiant and self.etudiant.filiere:
            self.formation = self.etudiant.filiere

        if self.frais_id:
            reference_amount = self.frais.montant
        elif self.paiement_type == "INSCRIPTION":
            reference_amount = self.formation.frais_inscription if self.formation_id else Decimal("0")
        else:
            reference_amount = self.formation.montant if self.formation_id else Decimal("0")
        existing_payments = Paiement.objects.filter(etudiant=self.etudiant)
        if self.frais_id:
            existing_payments = existing_payments.filter(frais=self.frais)
        else:
            existing_payments = existing_payments.filter(paiement_type=self.paiement_type)

        # Vérifier si c'est le premier paiement
        premier_paiement = not existing_payments.exclude(pk=self.pk).exists()

        if premier_paiement:
            self.montant_du = reference_amount
        else:
            self.montant_du = None

        total_paye = existing_payments.exclude(pk=self.pk).aggregate(models.Sum("montant_paye"))["montant_paye__sum"] or Decimal("0")
        total_paye += self.montant_paye

        premier = existing_payments.exclude(pk=self.pk).order_by("date_paiement").first()
        if premier and premier.montant_du:
            if total_paye > premier.montant_du:
                raise ValueError("Le montant payé dépasse le montant dû.")
            self.solde_restant = premier.montant_du - total_paye
        else:
            if total_paye > reference_amount:
                raise ValueError("Le montant payé dépasse le montant dû.")
            self.solde_restant = reference_amount - total_paye

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.etudiant.nom} - {self.formation.intitule}"
