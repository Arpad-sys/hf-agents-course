## RUNBOOK-DNS-01: Belső DNS és Névfeloldás
A belső hálózati szegmensekben saját, dedikált belső névfeloldót kell használni, és tiltani kell az engedélyezetlen külső DNS-szerverek megkerülését (DNS-over-HTTPS / külső resolver) a munkaállomásokon.

## RUNBOOK-BACKUP-02: Mentési és Pillanatkép (Snapshot) Stratégia
Kritikus rendszerváltoztatások és frissítések előtt mindig kötelező virtuálisgép-pillanatképet (snapshot) vagy fájlszintű mentést készíteni, valamint tesztelni a visszaállíthatóságot a 3-2-1 mentési szabály elvei szerint.