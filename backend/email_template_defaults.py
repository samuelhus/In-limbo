PLACEHOLDER_INFO = {
    "first": {"label": "Voornaam of gebruikersnaam", "example": "Lotte"},
    "first_fr": {"label": "Voornaam of gebruikersnaam (FR)", "example": "Lotte"},
    "applicant_name": {"label": "Naam van de aanvrager", "example": "Atelier Brussel"},
    "listing_title": {"label": "Titel van de aanbieding", "example": "Hout"},
    "released": {"label": "Vrijgekomen aantal", "example": "2"},
    "allocated": {"label": "Toegewezen aantal", "example": "1"},
    "contact_name": {"label": "Naam van de contactpersoon", "example": "Samuel"},
    "contact_email": {"label": "E-mailadres van de contactpersoon", "example": "samuel@example.com"},
    "contact_type": {"label": "Type contactbericht", "example": "vraag"},
    "contact_message": {"label": "Bericht van de contactpersoon", "example": "Hallo"},
    "reply_link": {"label": "Link om direct te antwoorden", "example": "Direct antwoorden →"},
    "photos": {"label": "Foto’s bij het contactbericht", "example": "Foto 1"},
    "full_name": {"label": "Volledige naam", "example": "Samuel Peeters"},
    "user_email": {"label": "E-mailadres van de nieuwe gebruiker", "example": "samuel@example.com"},
    "org_name": {"label": "Organisatienaam", "example": "Atelier Brussel"},
    "registration_type": {"label": "Type registratie", "example": "nieuwe organisatie"},
    "month_phrase": {"label": "Maandperiode van het bezoek", "example": "vorig maand"},
    "other_name": {"label": "Naam van de andere gesprekspartner", "example": "Samir"},
    "intro": {"label": "Inleiding van de berichtendigest", "example": "Samir stuurde je 2 berichten."},
    "messages": {"label": "Berichten in de digest", "example": "Bonjour"},
    "greeting": {"label": "Begroeting", "example": "Beste Atelier Brussel,"},
    "deadline_text": {"label": "Deadlinezin incl. datum of leeg", "example": " op 25 december 2026"},
}


def _t(title, subject, body, cta_text, placeholders):
    return {
        "title": title,
        "subject": subject,
        "body": body,
        "cta_text": cta_text,
        "placeholders": placeholders,
    }


DEFAULT_TEMPLATES = {
    "password_reset_request": {
        "label": "Wachtwoord reset aanvragen",
        "nl": _t(
            "Wachtwoord opnieuw instellen",
            "Wachtwoord opnieuw instellen — In Limbo",
            "Dag {first},\n\nJe hebt gevraagd om je wachtwoord opnieuw in te stellen.\n\nKlik op onderstaande knop om een nieuw wachtwoord in te stellen. De link is 24 uur geldig.\n\nAls je dit niet zelf hebt aangevraagd, kan je deze e-mail negeren.",
            "Stel nieuw wachtwoord in →",
            ["first"],
        ),
        "fr": _t(
            "Réinitialiser votre mot de passe",
            "Réinitialiser votre mot de passe — In Limbo",
            "Bonjour {first_fr},\n\nVous avez demandé à réinitialiser votre mot de passe.\n\nCliquez sur le bouton ci-dessous pour définir un nouveau mot de passe. Ce lien est valable 24 heures.\n\nSi vous n'êtes pas à l'origine de cette demande, vous pouvez ignorer cet e-mail.",
            "Définir un nouveau mot de passe →",
            ["first_fr"],
        ),
    },
    "password_reset_confirmation": {
        "label": "Wachtwoord gewijzigd",
        "nl": _t(
            "Wachtwoord gewijzigd",
            "Je wachtwoord is gewijzigd — In Limbo",
            "Dag {first},\n\nJe wachtwoord is succesvol gewijzigd.\n\nAls je dit niet zelf hebt gedaan, neem dan onmiddellijk contact op via info@inlimbo.be.",
            "Inloggen →",
            ["first"],
        ),
        "fr": _t(
            "Mot de passe modifié",
            "Votre mot de passe a été modifié — In Limbo",
            "Bonjour {first_fr},\n\nVotre mot de passe a été modifié avec succès.\n\nSi vous n'êtes pas à l'origine de ce changement, contactez-nous immédiatement via info@inlimbo.be.",
            "Se connecter →",
            ["first_fr"],
        ),
    },
    "account_validated": {
        "label": "Account geactiveerd",
        "nl": _t(
            "Welkom bij In Limbo",
            "Welkom bij In Limbo — je account is geactiveerd",
            "Dag {first},\n\nJe account is geactiveerd. Je hebt nu toegang tot de volledige catalogus en kan aanvragen indienen of materiaal aanbieden.\n\nBedankt om mee te bouwen aan een circulaire culturele sector in Brussel.",
            "Ga naar het platform →",
            ["first"],
        ),
        "fr": _t(
            "Bienvenue chez In Limbo",
            "Bienvenue chez In Limbo — votre compte est activé",
            "Bonjour {first},\n\nVotre compte est activé. Vous avez maintenant accès au catalogue complet et pouvez faire des demandes ou proposer du matériel.\n\nMerci de contribuer à un secteur culturel circulaire à Bruxelles.",
            "Accéder à la plateforme →",
            ["first"],
        ),
    },
    "new_application": {
        "label": "Nieuwe aanvraag",
        "nl": _t(
            "Nieuwe aanvraag op je aanbieding",
            "Nieuwe aanvraag op je aanbieding",
            "{applicant_name} heeft een aanvraag gedaan voor \"{listing_title}\".\n\nBekijk de motivatie en beslis wie de ontvanger wordt.",
            "Bekijk aanvraag →",
            ["applicant_name", "listing_title"],
        ),
        "fr": _t(
            "Nouvelle demande sur votre annonce",
            "Nouvelle demande sur votre annonce",
            "{applicant_name} a soumis une demande pour \"{listing_title}\".\n\nConsultez la motivation et décidez qui sera le destinataire.",
            "Voir la demande →",
            ["applicant_name", "listing_title"],
        ),
    },
    "application_withdrawn": {
        "label": "Aanvraag ingetrokken",
        "nl": _t(
            "Aanvraag ingetrokken — voorraad terug beschikbaar",
            "Aanvraag ingetrokken — voorraad terug beschikbaar",
            "{applicant_name} heeft zijn aanvraag ingetrokken voor \"{listing_title}\" ({released}x vrijgekomen). Je kan een nieuwe ontvanger aanduiden voor dat aantal.\n\nEr is opnieuw voorraad beschikbaar voor deze aanbieding.",
            "Bekijk aanbieding →",
            ["applicant_name", "listing_title", "released"],
        ),
        "fr": _t(
            "Demande retirée — stock à nouveau disponible",
            "Demande retirée — stock à nouveau disponible",
            "{applicant_name} a retiré sa demande pour \"{listing_title}\" ({released}x libéré(s)). Vous pouvez désigner un nouveau destinataire pour cette quantité.\n\nDu stock est à nouveau disponible pour cette annonce.",
            "Voir l'annonce →",
            ["applicant_name", "listing_title", "released"],
        ),
    },
    "selected_as_receiver": {
        "label": "Geselecteerd als ontvanger",
        "nl": _t(
            "Je bent geselecteerd als ontvanger",
            "Je bent geselecteerd als ontvanger",
            "Je bent aangeduid als ontvanger van {allocated}x \"{listing_title}\". Bekijk de contactgegevens van de aanbieder.\n\nSpreek af met de aanbieder en haal het materiaal op.",
            "Bekijk aanbieding →",
            ["allocated", "listing_title"],
        ),
        "fr": _t(
            "Vous avez été sélectionné comme destinataire",
            "Vous avez été sélectionné comme destinataire",
            "Vous avez été désigné comme destinataire de {allocated}x \"{listing_title}\". Consultez les coordonnées du donateur.\n\nConvenez d'un rendez-vous avec le donateur et récupérez le matériel.",
            "Voir l'annonce →",
            ["allocated", "listing_title"],
        ),
    },
    "unrehomed": {
        "label": 'Aanbieding terug beschikbaar',
        "nl": _t('Aanbieding terug beschikbaar', 'Aanbieding terug beschikbaar', 'De aanbieding "{listing_title}" is terug beschikbaar. Je aanvraag is opnieuw open.\n\nJe staat opnieuw in de wachtrij voor deze aanbieding.', 'Bekijk aanbieding →', ["listing_title"]),
        "fr": _t('Annonce à nouveau disponible', 'Annonce à nouveau disponible', 'L\'annonce "{listing_title}" est à nouveau disponible. Votre demande est de nouveau ouverte.\n\nVous êtes de nouveau dans la file d\'attente pour cette annonce.', "Voir l'annonce →", ["listing_title"]),
    },
    "newsletter_confirmation": {
        "label": 'Bevestig je inschrijving op de nieuwsbrief',
        "nl": _t('Bevestig je inschrijving op de nieuwsbrief', 'Bevestig je inschrijving op de nieuwsbrief — In Limbo', 'Hallo,\n\nIemand (hopelijk jij) heeft dit e-mailadres ingeschreven op de nieuwsbrief van In Limbo.\n\nKlik op de knop hieronder om je inschrijving te bevestigen. Deze link is 3 dagen geldig.\n\nNiet jij? Dan kan je deze mail negeren — er wordt dan niets naar dit adres verstuurd.', 'Mijn inschrijving bevestigen →', []),
        "fr": _t('Confirmez votre inscription à la newsletter', 'Confirmez votre inscription à la newsletter — In Limbo', "Bonjour,\n\nQuelqu'un (espérons-le, vous) a inscrit cette adresse e-mail à la newsletter d'In Limbo.\n\nCliquez sur le bouton ci-dessous pour confirmer votre inscription. Ce lien est valable 3 jours.\n\nVous n'êtes pas à l'origine de cette demande ? Vous pouvez ignorer cet e-mail — rien ne sera envoyé à cette adresse.", 'Confirmer mon inscription →', []),
    },
    "contact_message": {
        "label": 'Nieuw contactbericht',
        "nl": _t('Nieuw contactbericht', 'Contactbericht: {contact_name}', '{contact_name} ({contact_email}) heeft een bericht achtergelaten via /contact.\n\nType: {contact_type}\n\n{contact_message}\n\n{reply_link}\n\n{photos}', None, ["contact_name", "contact_email", "contact_type", "contact_message", "reply_link", "photos"]),
        "html_placeholders": ["reply_link", "photos"],
    },
    "new_registration": {
        "label": 'Nieuwe registratie',
        "nl": _t('Nieuwe registratie', 'Nieuwe registratie: {full_name} ({org_name})', '{full_name} ({user_email}) heeft zich geregistreerd bij {org_name} ({registration_type}).\n\nDeze gebruiker wacht op validatie in het admin panel.', 'Bekijk admin panel →', ["full_name", "user_email", "org_name", "registration_type"]),
    },
    "photo_reminder_platform": {
        "label": 'Deel een foto van het resultaat',
        "nl": _t('Deel een foto van het resultaat', 'Herinnering: deel een foto van het resultaat', 'Zo\'n 3 maanden geleden ontving je via In Limbo "{listing_title}".\n\nZou je een foto kunnen doorsturen van het resultaat? Dat helpt ons om de impact van hergebruik zichtbaar te maken.', 'Bekijk aanbieding →', ['listing_title']),
        "fr": _t('Partagez une photo du résultat', 'Rappel : partagez une photo du résultat', "Il y a environ 3 mois, vous avez reçu via In Limbo « {listing_title} ».\n\nPourriez-vous nous envoyer une photo du résultat ? Cela nous aide énormément à rendre visible l'impact du réemploi.", "Voir l'annonce →", ['listing_title']),
    },
    "photo_reminder_checkout": {
        "label": 'Deel een foto van het resultaat',
        "nl": _t('Deel een foto van het resultaat', 'Herinnering: deel een foto van het resultaat', 'U kwam {month_phrase} langs in ons magazijn om materiaal op te halen.\n\nZou je een foto kunnen doorsturen van het resultaat? Dat helpt ons om de impact van hergebruik zichtbaar te maken.', None, ['month_phrase']),
        "fr": _t('Partagez une photo du résultat', 'Rappel : partagez une photo du résultat', "Vous êtes passé {month_phrase} à notre entrepôt pour récupérer du matériel.\n\nPourriez-vous nous envoyer une photo du résultat ? Cela nous aide énormément à rendre visible l'impact du réemploi.", None, ['month_phrase']),
    },
    "message_digest": {
        "label": 'Je hebt nieuwe berichten',
        "nl": _t('Je hebt nieuwe berichten', 'Nieuwe berichten van {other_name}', '{intro}\n\n{messages}', 'Bekijk aanbieding →', ["other_name", "intro", "messages"]),
        "fr": _t('Vous avez de nouveaux messages', 'Nouveaux messages de {other_name}', '{intro}\n\n{messages}', "Voir l'annonce →", ["other_name", "intro", "messages"]),
        "html_placeholders": ["messages"],
    },
    "dropoff_deadline_approaching": {
        "label": 'Dropoff — deadline nadert',
        "nl": _t('Deadline nadert', "Deadline aanbieding In Limbo - '{listing_title}'", "{greeting}\n\nDe deadline van je aanbieding '{listing_title}'{deadline_text} nadert, maar we hebben nog geen match gevonden. We vinden de materialen echter wel interessant voor onze partners.\n\nAls de materialen weg moeten, kunnen ze altijd in ons magazijn worden afgezet. Laat het ons weten als je dat wilt; dan sturen we een code voor de drop-offzone. Je kunt de materialen ook op donderdag langskomen om ze af te zetten.\n\nMet vriendelijke groeten,\nIn Limbo", None, ['greeting', 'listing_title', 'deadline_text']),
        "fr": _t('Deadline nadert', "Échéance offre In Limbo - '{listing_title}'", "{greeting}\n\nL’échéance de votre offre '{listing_title}'{deadline_text} approche, mais nous n’avons pas encore trouvé de correspondant. Nous trouvons cependant les matériaux intéressants pour nos partenaires.\n\nSi les matériaux doivent être enlevés, ils peuvent toujours être déposés dans notre entrepôt. Faites-nous savoir si vous le souhaitez ; nous vous enverrons alors un code pour la zone de drop-off. Vous pouvez aussi passer un jeudi pour les déposer.\n\nCordialement,\nIn Limbo", None, ['greeting', 'listing_title', 'deadline_text']),
    },
    "dropoff_listing_expired_unrehomed": {
        "label": 'Dropoff — deadline verstreken',
        "nl": _t('Deadline verstreken', "Deadline aanbieding In Limbo - '{listing_title}'", "{greeting}\n\nDe deadline van je aanbieding '{listing_title}'{deadline_text} is verstreken, maar we hebben nog geen match gevonden. We vinden de materialen echter wel interessant voor onze partners.\n\nAls de materialen weg moeten, kunnen ze altijd in ons magazijn worden afgezet. Laat het ons weten als je dat wilt; dan sturen we een code voor de drop-offzone. Je kunt de materialen ook op donderdag langskomen om ze af te zetten.\n\nMet vriendelijke groeten,\nIn Limbo", None, ['greeting', 'listing_title', 'deadline_text']),
        "fr": _t('Deadline verstreken', "Échéance offre In Limbo - '{listing_title}'", "{greeting}\n\nL’échéance de votre offre '{listing_title}'{deadline_text} est passée, mais nous n’avons pas encore trouvé de correspondant. Nous trouvons cependant les matériaux intéressants pour nos partenaires.\n\nSi les matériaux doivent être enlevés, ils peuvent toujours être déposés dans notre entrepôt. Faites-nous savoir si vous le souhaitez ; nous vous enverrons alors un code pour la zone de drop-off. Vous pouvez aussi passer un jeudi pour les déposer.\n\nCordialement,\nIn Limbo", None, ['greeting', 'listing_title', 'deadline_text']),
    },
}
