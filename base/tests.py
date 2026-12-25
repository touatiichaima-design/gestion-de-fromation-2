import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Activity, Formateur, Formation, Notification, Participant, Profile


def make_formation(formateur, name="Docker & K8s", **extra):
    today = datetime.date.today()
    data = dict(name=name, num_salle="A1", domaine="DevOps", formateur=formateur,
                date_debut=today, date_fin=today + datetime.timedelta(days=3), max_places=20)
    data.update(extra)
    return Formation.objects.create(**data)


class PagesPubliquesTests(TestCase):
    """Les pages accessibles sans connexion répondent correctement."""

    def test_accueil(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)

    def test_connexion(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    def test_inscription(self):
        self.assertEqual(self.client.get(reverse("register")).status_code, 200)

    def test_admin_login(self):
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)

    def test_profil_exige_une_connexion(self):
        r = self.client.get(reverse("profile"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("login"), r["Location"])


class FormationModeleTests(TestCase):
    def setUp(self):
        self.formateur = Formateur.objects.create(nom="Ben Salah", prenom="Amine")

    def test_nom_long_cree_une_notification(self):
        """Régression : un nom de plus de 17 caractères faisait planter la création."""
        nom = "Kubernetes et Docker pour debutants avances"[:50]
        f = make_formation(self.formateur, name=nom)
        self.assertTrue(Notification.objects.filter(name__contains=nom).exists())
        f.name = nom.upper()
        f.save()
        f.delete()
        self.assertEqual(Notification.objects.count(), 3)

    def test_plus_de_20_formations(self):
        """Régression : save() bloquait toute création au-delà de max_places formations."""
        for i in range(22):
            make_formation(self.formateur, name=f"Formation {i}")
        self.assertEqual(Formation.objects.count(), 22)

    def test_str(self):
        f = make_formation(self.formateur)
        self.assertEqual(str(f), "Docker & K8s par Ben Salah")

    def test_slug_genere(self):
        f = make_formation(self.formateur)
        self.assertTrue(f.slug)


class InscriptionFormationTests(TestCase):
    def setUp(self):
        self.formateur = Formateur.objects.create(nom="Trabelsi", prenom="Sarra")
        self.user = User.objects.create_user("alice", "alice@test.tn", "MotDePasse-Test-123")
        self.client.login(username="alice", password="MotDePasse-Test-123")

    def test_inscription_sans_fiche_participant(self):
        """Régression : erreur 500 si l'utilisateur n'avait pas de fiche Participant."""
        f = make_formation(self.formateur, name="Securite des applications web")
        r = self.client.get(reverse("join_formation", args=[f.slug]))
        self.assertEqual(r.status_code, 302)
        participant = Participant.objects.get(user=self.user)
        self.assertIn(participant, f.participant.all())
        self.assertTrue(Activity.objects.filter(user=self.user).exists())

    def test_double_inscription_refusee(self):
        f = make_formation(self.formateur)
        self.client.get(reverse("join_formation", args=[f.slug]))
        r = self.client.get(reverse("join_formation", args=[f.slug]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(f.participant.count(), 1)

    def test_formation_complete(self):
        f = make_formation(self.formateur, max_places=1)
        autre = User.objects.create_user("bob", "bob@test.tn", "MotDePasse-Test-456")
        f.participant.add(Participant.objects.create(user=autre))
        self.client.get(reverse("join_formation", args=[f.slug]))
        self.assertEqual(f.participant.count(), 1)

    def test_desinscription(self):
        f = make_formation(self.formateur)
        self.client.get(reverse("join_formation", args=[f.slug]))
        r = self.client.get(reverse("leave_formation", args=[f.slug]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(f.participant.count(), 0)

    def test_detail_formation_inconnue(self):
        self.assertEqual(self.client.get(reverse("formation2", args=["inconnue"])).status_code, 404)

    def test_pages_connectees(self):
        f = make_formation(self.formateur)
        for url in [reverse("home"), reverse("formation", args=[f.slug])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_deconnexion_par_lien(self):
        r = self.client.get(reverse("logout"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)

    def test_profil_sans_photo(self):
        """Régression : une image absente faisait planter les pages (image.url)."""
        Profile.objects.create(user=self.user, name="alice")
        make_formation(self.formateur)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)


class ConnexionErroneeTests(TestCase):
    def test_mauvais_mot_de_passe(self):
        """L'accès est refusé et un message explique pourquoi."""
        User.objects.create_user("dora", "dora@test.tn", "MotDePasse-Test-321")
        r = self.client.post(reverse("login"), {"username": "dora", "password": "faux"})
        self.assertContains(r, "Identifiant ou mot de passe incorrect")
        self.assertNotIn("_auth_user_id", self.client.session)


class DroitsAdministrateurTests(TestCase):
    """Seul un administrateur gère les formations et les formateurs."""

    def setUp(self):
        self.formateur = Formateur.objects.create(nom="Gharbi", prenom="Ali")
        self.formation = make_formation(self.formateur)
        self.urls = [
            reverse("create_formation"),
            reverse("update_formation", args=[self.formation.slug]),
            reverse("delete_formation", args=[self.formation.slug]),
            reverse("formateur-list"),
            reverse("formateur-create"),
            reverse("formateur-update", args=[self.formateur.pk]),
            reverse("formateur-delete", args=[self.formateur.pk]),
        ]

    def test_acces_refuse_aux_non_administrateurs(self):
        for url in self.urls:   # visiteur : renvoyé vers la connexion
            for r in (self.client.get(url), self.client.post(url)):
                self.assertEqual(r.status_code, 302, url)
                self.assertIn(reverse("login"), r["Location"], url)
        self.client.force_login(User.objects.create_user("eve", password="MotDePasse-Test-654"))
        for url in self.urls:   # participant connecté : accès interdit
            for r in (self.client.get(url), self.client.post(url)):
                self.assertEqual(r.status_code, 403, url)
        self.assertTrue(Formation.objects.filter(pk=self.formation.pk).exists())
        self.assertTrue(Formateur.objects.filter(pk=self.formateur.pk).exists())

    def test_acces_autorise_a_l_administrateur(self):
        self.client.force_login(User.objects.create_user("adm", password="MotDePasse-Test-987", is_staff=True))
        for url in self.urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.post(reverse("delete_formation", args=[self.formation.slug]))
        self.assertFalse(Formation.objects.filter(pk=self.formation.pk).exists())


class ProfilAdministrateurTests(TestCase):
    """Un superutilisateur créé sans fiche Profile peut ouvrir sa page de profil."""

    def test_profil_superuser_sans_fiche(self):
        admin = User.objects.create_superuser("admin_test", "admin@test.tn", "motdepasse-test")
        self.client.force_login(admin)
        r = self.client.get(reverse("profile"))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Profile.objects.filter(user=admin).exists())


class HttpsDerriereProxyTests(TestCase):
    """Connexion par formulaire en HTTPS derrière l'Ingress (X-Forwarded-Proto)."""

    def test_connexion_https_derriere_proxy(self):
        from django.test import Client, override_settings
        User.objects.create_user("carol", "carol@test.tn", "MotDePasse-Test-789")
        c = Client(enforce_csrf_checks=True)
        hdr = {"HTTP_HOST": "formation.pfe.local", "HTTP_X_FORWARDED_PROTO": "https"}
        with override_settings(ALLOWED_HOSTS=["formation.pfe.local"]):
            page = c.get(reverse("login"), **hdr)
            token = page.cookies["csrftoken"].value
            r = c.post(reverse("login"), {"username": "carol", "password": "MotDePasse-Test-789",
                                          "csrfmiddlewaretoken": token},
                       HTTP_ORIGIN="https://formation.pfe.local",
                       HTTP_REFERER="https://formation.pfe.local/accounts/login/", **hdr)
        self.assertEqual(r.status_code, 302)
