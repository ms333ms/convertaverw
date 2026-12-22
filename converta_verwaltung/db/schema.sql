-- Converta Verwaltung – Datenbankschema
-- Version 1.1

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS kunden (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    firma           TEXT NOT NULL,
    ansprechpartner TEXT,
    email           TEXT,
    telefon         TEXT,
    strasse         TEXT,
    plz             TEXT,
    ort             TEXT,
    ust_idnr        TEXT,
    notizen         TEXT,
    erstellt_am     DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS auftraege (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    kunde_id        INTEGER NOT NULL REFERENCES kunden(id) ON DELETE RESTRICT,
    auftragsnummer  TEXT UNIQUE NOT NULL,
    eingang_am      DATE NOT NULL,
    status          TEXT NOT NULL DEFAULT 'angefragt'
                    CHECK (status IN ('angefragt', 'in_bearbeitung',
                                      'geprueft', 'versendet',
                                      'bezahlt', 'storniert')),
    zeichenzahl     INTEGER,
    preis_cent      INTEGER,
    rechnung_nummer TEXT UNIQUE,
    rechnung_am     DATE,
    versendet_am    DATE,
    bezahlt_am      DATE,
    notizen         TEXT,
    erstellt_am     DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_auftraege_kunde ON auftraege(kunde_id);
CREATE INDEX IF NOT EXISTS idx_auftraege_status ON auftraege(status);
CREATE INDEX IF NOT EXISTS idx_auftraege_eingang ON auftraege(eingang_am);

CREATE TABLE IF NOT EXISTS dokumente (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    auftrag_id      INTEGER NOT NULL REFERENCES auftraege(id) ON DELETE CASCADE,
    typ             TEXT NOT NULL
                    CHECK (typ IN ('quelle', 'xml', 'pruefprotokoll', 'rechnung', 'email')),
    dateiname       TEXT NOT NULL,
    pfad            TEXT NOT NULL,
    hochgeladen_am  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dokumente_auftrag ON dokumente(auftrag_id);

CREATE TABLE IF NOT EXISTS ereignisse (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    auftrag_id      INTEGER NOT NULL REFERENCES auftraege(id) ON DELETE CASCADE,
    zeitpunkt       DATETIME DEFAULT CURRENT_TIMESTAMP,
    beschreibung    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ereignisse_auftrag ON ereignisse(auftrag_id);
