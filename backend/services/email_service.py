"""Email handling service for sending asset reports and leasing contracts."""
from html import escape

from flask import current_app
from rkdigi.email_handling import EmailSender

from datetime import date


_DANISH_MONTHS = {
    1: "januar",
    2: "februar",
    3: "marts",
    4: "april",
    5: "maj",
    6: "juni",
    7: "juli",
    8: "august",
    9: "september",
    10: "oktober",
    11: "november",
    12: "december",
}


class AssetEmailService:
    """Service for sending annual asset register emails."""

    def __init__(self) -> None:
        self.email_sender: EmailSender | None = None

    @staticmethod
    def _format_danish_date(date_value: date, include_year: bool = True) -> str:
        """
        Format a date in Danish style, optionally including the year.

        :param date_value: The date to format.
        :param include_year: Whether to include the year in the formatted date.
        :return: The formatted date string.
        """
        month = _DANISH_MONTHS[date_value.month]

        if include_year:
            return f"{date_value.day}. {month} {date_value.year}"

        return f"{date_value.day}. {month}"

    @staticmethod
    def _format_amount(value: float | None) -> str:
        """
        Format a numeric value as a string with thousands separator.

        :param value: The numeric value to format.
        :return: The formatted string.
        """
        if value is None:
            return "0"

        return f"{value:,.0f}".replace(",", ".")

    def _build_asset_table(
            self,
            assets: list[object],
            profit_center: str,
            fiscal_year: int) -> str:
        """
        Build the HTML table for the asset register.

        :param assets: The list of asset objects to include in the table.
        :param profit_center: The profit center associated with the assets.
        :param fiscal_year: The fiscal year for the asset register.
        :return: The HTML string representing the asset table.
        """
        rows = []

        for asset in assets:
            acquisition_year = (
                asset.acquisition_date.year
                if asset.acquisition_date
                else ""
            )

            rows.append(f"""
                <tr>
                    <td>{escape(str(asset.asset_number or ""))}</td>
                    <td>{escape(str(asset.institution_type or ""))}</td>
                    <td>{escape(str(asset.category or ""))}</td>
                    <td>{escape(str(profit_center or ""))}</td>
                    <td>{escape(str(asset.description or ""))}</td>
                    <td>{escape(str(asset.supplementary_information or ""))}</td>
                    <td style="text-align:right;">
                        {self._format_amount(value=asset.book_value)}
                    </td>
                    <td style="text-align:center;">
                        {escape(str(acquisition_year))}
                    </td>
                </tr>
            """)

        return f"""
            <table style="
                border-collapse:collapse;
                font-size:15px;
                font-family:Calibri,sans-serif;
                text-align:left;
            ">
                <tr>
                    <th colspan="8"
                        style="background-color:#D9E1F2;
                            text-align:left;
                            font-size:16px;
                            padding:10px;">
                        Anlægskartotek for {escape(str(profit_center))}
                        pr. 31. december {fiscal_year - 1}
                    </th>
                </tr>
                <tr>
                    <th>Anlægsnr. Opus</th>
                    <th>Inst.type</th>
                    <th>Kategori</th>
                    <th>Placering</th>
                    <th>Betegnelse</th>
                    <th>Supplerende oplysninger</th>
                    <th>Bogført værdi</th>
                    <th>Ansk.år</th>
                </tr>
                {''.join(rows)}
            </table>
        """

    def build_email(
            self,
            recipient_name: str,
            profit_center: str,
            fiscal_year: int,
            deadline: date,
            assets: list[object],
    ) -> str:
        """
        Build the annual asset maintenance email.

        :recipient_name: The name of the email recipient.
        :profit_center: The profit center associated with the assets.
        :fiscal_year: The fiscal year for which the email is being sent.
        :deadline: The deadline for submitting the asset information.
        :assets: The list of asset objects to be included in the email.
        """
        deadline_text = self._format_danish_date(date_value=deadline)
        deadline_short = self._format_danish_date(
            date_value=deadline,
            include_year=False,
        )

        # Singular/plural wording
        plural = " og " in recipient_name

        title = "I" if plural else "du"
        title2 = "jer" if plural else "dig"

        asset_table = self._build_asset_table(
            assets=assets,
            profit_center=profit_center,
            fiscal_year=fiscal_year,
        )
        config = current_app.config

        subject = (
            f"Ajourføring af anlægskartotek og leasingoversigt "
            f"{fiscal_year} for {profit_center} "
            f" - frist {deadline_short}"
        )

        body = f"""
        <html>
        <style>
            th {{ background-color: #5B9BD5;}}
            th, td {{ padding: 0 10px; }}
            table, th, tr, td {{
                font-size:15px;
                font-family:Calibri,sans-serif;
                text-align:left;
                border:1px solid black;
                border-collapse:collapse;
            }}
            p {{
                margin:0cm;
                font-size:15px;
                font-family:Calibri,sans-serif;
            }}
        </style>
        <body>
        <p>

        Hej {escape(recipient_name)}<br><br>

        Godt nytår.<br><br>

        I forbindelse med regnskabsafslutningen skal kommunens anlægskartotek og oversigt
        over leasingaftaler ajourføres. For at dette kan gennemføres inden lukning af 
        regnskab {fiscal_year}, skal vi have ajourføringsoplysninger retur på formularen
        <b><u>senest {deadline_text}</u></b>.<br><br>

        Du kan tilgå indberetningen via følgende link:<br>
        <a href="{escape(config['XFLOW_URL'])}">Åbn XFlow-indberetning</a><br><br>

        Alle beløb på formularen skal angives
        <b>eksklusive moms</b>.<br><br>

        Vær opmærksom på formularen skal udfyldes uanset om der har været ændringer
        eller ej.<br><br>

        Hvis {title} mener, at en anden person helt eller delvist skal ajourføre
        oplysninger for {escape(str(profit_center))}, bedes {title} give mig
        besked herom hurtigst muligt.<br><br>

        Tilgang af anlægsaktiver skal kun medtages, hvis anskaffelsesværdien
        overstiger 100.000 kr. ekskl. moms - uanset om aktivet er købt
        eller leaset. Flere ensartede mindre anskaffelser skal ikke medtages, 
        selvom de samlet set overstiger 100.000 kr. Eksempelvis skal 30
        pc'er á 5.000 kr.
        <u><i>ikke</i></u> medtages.<br><br>

        Husk at påføre bilagsnumre fra Opus som dokumentation for indkøb.
        Hvis der er flere bilagsnumre til samme indkøb, kan de adskilles med komma.
        Alternativt kan bilagsnumrene anføres i bemærkningsfeltet nederst i formularen.
        <br><br>

        Hvis et aktiv er solgt eller på anden vis bortskaffet i løbet af {fiscal_year},
        skal det registreres i formularen som afgang. Det er ikke nødvendigt at anføre
        en eventuel salgspris.<br><br>

        Nye leasingaftaler registreres uanset beløbsstørrelse.<br><br>

        <b>Oversigt over det nuværende anlægskartotek</b><br>

        Nedenfor er indsat en oversigt over den del af kommunens anlægskartotek,
        der vedrører {escape(str(profit_center))}.<br><br>

        Et eventuelt 'L -' i starten af anlægsbetegnelsen angiver, at anlægget er
        leaset.<br>

        {title.capitalize()} skal ikke forholde {title2} til aktivets bogførte
        værdi. Beløbet svarer til den afskrevne værdi ultimo {fiscal_year - 1} og
        er derfor ikke et udtryk for aktivets faktiske værdi.<br>

        Hvis den bogførte værdi er 0 kr., betyder det således, at aktivet er
        fuldt afskrevet - ikke at det er uden værdi.<br><br>

        I oversigten fremgår det anskaffelsesår, der er registreret i
        anlægskartoteket. For nyere aktiver bør anskaffelsesåret være retvisende,
        men for aktiver anskaffet før kommunesammenlægningen i 2007 kan der
        være betydelig usikkerhed.<br><br>

        Hvis der er fejl eller mangler i oversigten, bedes {title} gøre opmærksom
        på dette i svaret.<br><br>

        Vær desuden opmærksom på, at eventuelle bygninger og køretøjer som 
        administreres af Ejendomsservice, også fremgår af oversigten.<br>

        {title.capitalize()} behøver dog ikke forholde {title2} til disse anlæg,
        da Ejendomsservice selv indsender ændringer, de har 
        registreret.<br><br>

        {asset_table}

        <br><br>

        Venlig hilsen<br><br>

        <span style="color:#7F7F7F;">
            {escape(config['EMAIL_SENDER_NAME'])}<br>
            {escape(config['EMAIL_TITLE'])}<br><br>
            {escape(config['EMAIL_DEPARTMENT'])}<br>
            {escape(config['EMAIL_ADDRESS'])}<br>
            {escape(config['EMAIL_POSTAL_CODE'])}<br><br>
            {escape(config['EMAIL_PHONE'])}<br>
            <a href="mailto:{escape(config['EMAIL_CONTACT_EMAIL'])}"
            style="color:#7F7F7F;text-decoration:none;">
                {escape(config['EMAIL_CONTACT_EMAIL'])}
            </a><br><br>
            <a href="{escape(config['EMAIL_WEBSITE'])}"
            style="color:#7F7F7F;text-decoration:none;">
                {escape(config['EMAIL_WEBSITE'])}
            </a><br><br>
        </span>

        <hr>

        <span style="
            font-size:15px;
            font-family:Calibri, sans-serif;
            color:rgb(127,127,127);
        ">
            Beskyttelse af dine personlige oplysninger er vigtig for os.<br>
            På https://www.rander.dk/databeskyttelse kan du læse om, hvordan
            Randers Kommune behandler dine personoplysninger. 
        </span>

        </p>
        </body>
        </html>
        """

        return subject, body

    def send_report_email(
            self,
            recipient: str,
            recipient_name: str,
            profit_center: str,
            fiscal_year: int,
            deadline: date,
            assets: list[object],
    ) -> None:
        """
        Send a report email to the specified recipient.

        :param recipient: The email address of the recipient.
        :param recipient_name: The name of the recipient.
        :param profit_center: The profit center associated with the report.
        :param fiscal_year: The fiscal year of the report.
        :param deadline: The deadline for the report.
        :param assets: The assets to be included in the report.
        """
        subject, body = self.build_email(
            recipient_name=recipient_name,
            profit_center=profit_center,
            fiscal_year=fiscal_year,
            deadline=deadline,
            assets=assets,
        )

        if self.email_sender is None:
            self.email_sender = EmailSender(
                smtp_server=current_app.config["SMTP_SERVER"],
            )

        self.email_sender.send_email(
            recipients=[recipient],
            sender=current_app.config["SMTP_SENDER"],
            subject=subject,
            body=body,
        )
