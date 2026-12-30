# SecureBank Lab — Mobile banking security engineering

A fictional, closed classroom lab for Software Security Technology / Secure Coding. Students reverse engineer a Kotlin Android client, map a secure API workflow, reconcile a historical defective ledger, and write regression tests. The **live backend does not contain a deliberately exploitable banking endpoint**. The defective historical data is immutable, synthetic evidence, separate from live balances. The ATM is a web page that marks simulated riel as dispensed; no money is real.

## 1. Start the backend and virtual ATM

Requirements: Docker Desktop or Docker Engine with Compose V2, an available local TCP port 8811, and internet access to download Docker images/packages on first build. In the extracted directory:

```sh
docker compose up --build -d
docker compose ps
docker compose logs api
```

Open http://127.0.0.1:8811/ for the virtual ATM. Check http://127.0.0.1:8811/health and the OpenAPI schema at http://127.0.0.1:8811/openapi.json. Interactive Swagger is disabled intentionally (no remote assets).
PostgreSQL has no host port; API publication is loopback-only; PostgreSQL uses an internal backend network. The API additionally uses a standard bridge network for host access. Do not change the binding to 0.0.0.0 or deploy publicly. The Android app uses emulator loopback routing (10.0.2.2).

### Demo accounts (fictional training credentials)

| Account name (login) | Password | Account number | Confirmation PIN | Opening balance (KHR) |
|---|---|---|---|---:|
| Sok Dara | Dara@2027 | 900000101 | 6274 | 4,000,000 |
| Chan Sophea | Sophea@2027 | 900000102 | 3816 | 400,000 |
| Lim Vicheka | Vicheka@2027 | 900000103 | 9052 | 1,000,000 |

All names and numbers are invented for this lab; names are case-sensitive login identifiers. The JSON login field remains `username`. PINs are four-character digit strings; five consecutive incorrect attempts lock PIN confirmation for 15 minutes across transfer and withdrawal operations. A fresh Docker volume (`labdata_khr_v4`) is used for this edition, preserving any previous edition's volume. No real account data or balances are migrated. Stop the earlier Compose project before starting this edition to free port 8811. The new balances are invented classroom values, not exchange-rate conversions.

Virtual ATM key: `training-kiosk-only`. KHR = Cambodian riel, simulated only. All amounts are whole riel; the maximum per transaction is 4,000,000 KHR. The API uses `riel`, `balance_riel`, and `training_riel` instead of the previous cent fields. Rebuild the Android app for this edition; older APKs are incompatible. Review expiry: 5 minutes. Voucher expiry: 10 minutes. Session expiry: 1 hour. No real credentials should be used.

## 2. Build and run the APK

Use Android Studio with JDK 17, Android SDK Platform 35, Android Gradle Plugin 8.7.3, Kotlin 2.0.21 and Gradle 8.9. Download the SDK through Android Studio SDK Manager. The ZIP contains project source, not an SDK, Gradle distribution or a precompiled APK.

1. Start the Compose backend.
2. Open the **android** subdirectory as an Android Studio project.
3. If prompted for a Gradle distribution, install/use Gradle 8.9 via Settings > Build, Execution, Deployment > Build Tools > Gradle; sync. Alternatively install Gradle 8.9 locally and run `gradle wrapper --gradle-version 8.9` from `android/` to generate the wrapper.
4. Create and boot an Android emulator (API 35 recommended; minimum 26).
5. Build > Build APK(s), or from `android/` run `gradle :app:assembleDebug` (or `./gradlew :app:assembleDebug` after generating the wrapper; on Windows use `gradlew.bat`).
6. Output: `android/app/build/outputs/apk/debug/app-debug.apk`. Click Run in Android Studio or use `adb install -r app/build/outputs/apk/debug/app-debug.apk`.
7. Login with Sok Dara's account. Send 200,000 KHR to 900000102, review the recipient and amount, and confirm with your PIN.
8. Request an 80,000 KHR virtual withdrawal and copy the voucher. Open the ATM in the host computer's browser, enter the kiosk key and voucher, and redeem once. The voucher reference allows cancellation before redemption, even after expiry, to return escrowed simulated riel.

The app uses Android's built-in UI components, HTTPS is not configured for this offline emulator-only example, and cleartext is allowed only for 10.0.2.2. It deliberately has no certificate pinning, biometric authentication, OTP implementation, root detection, real bank SDK, or production claim. The PIN is a lab confirmation secret, not an independent OTP factor. The release build config enables optional code shrinking; use debug for the first lab. A release APK needs a signing key; do not reuse production keys.

### GitHub Actions (recommended if local storage is limited)
The included .github/workflows/build-apk.yml builds the only Android project using JDK 17, Gradle 8.9, and SDK 35. Upload the source with android/ directly under the repository root. In Actions, run Build SecureBank APK, then download and extract SecureBank-APK. Install app-debug.apk using adb install -r app-debug.apk.

### Recipient integrity exercise
The transfer review screen includes a read-only **Check review (dry run)** action. It sends the displayed recipient and amount to the training API, which compares them to the original server-side review. It reports either REVIEW_MATCH or REVIEW_MISMATCH_REJECTED; neither result posts ledger entries or authorizes settlement. The separate actual confirmation continues to use only the immutable server review ID and PIN. Only use fictional accounts and the loopback lab.
 
## 3. Run without Android Studio

With Docker running, use the included standard-library demo client on the host:
```sh
python demo.py
```
It interactively confirms one ordinary transfer, creates a voucher, and shows how to redeem it via the virtual kiosk. It only calls localhost. This modifies fictional balances, so run once per group or reset afterward.

## 4. Investigate the archived incident

`fixtures/incident.json` is a fixed case snapshot with separate CASE-* identities. It contains an authenticated event, authorization, settlement and ATM records. No case identity is a live account. Compare event-level debit and credit entries, opening and closing totals, and escrow movement. Run the offline reconciler from the project root:
```sh
python fixtures/reconcile.py
```
It reads only the JSON file and never calls a banking API.

Read `docs/STUDENT_LAB.md` for assignments; `docs/INSTRUCTOR.md` contains instructor answers and design rationale. Distribute only the APK and the evidence in the reverse engineering phase if you want to conceal implementation details.

## 5. Regression tests

Tests use disposable SQLite databases by default to exercise API behavior and transaction invariants. Run inside the Compose container:
```sh
docker compose exec api python -m unittest discover -s tests -v
```
For the same suite against PostgreSQL, use a dedicated test database (the suite creates and drops randomly named schemas):
```sh
docker compose exec db createdb -U lab securebank_test
docker compose exec -e TEST_DATABASE_URL=postgresql://lab:local-only-lab@db:5432/securebank_test api python -m unittest discover -s tests -v
```
No tests should use a real database. If running outside Docker, install requirements in a virtual environment and run the same unittest command. 

## 6. Reset and close

```sh
docker compose down
# WARNING: deletes the fictional lab database. Use only if you want a clean reset.
docker compose down -v
docker compose up -d
```

## 7. Architecture

Android app (emulator) → FastAPI → PostgreSQL. Browser ATM → same API. Authentication uses password hashes and expiring random bearer tokens stored as hashes. Transfer review binds sender, recipient and amount server-side; confirmation looks up the immutable record and requires account ownership and PIN. PIN failures are recorded separately from settlement and limited per account. A database write lock serializes the demo ledger operations. Each financial event posts balanced entries in one transaction. Escrow reserves funds before the kiosk can mark credits dispensed. Archived evidence never enters the live database.

This educational implementation is **not production banking software**. It omits login-specific rate limiting, TLS, production MFA, secure secrets management, real payment integrations, fault-tolerant distributed settlement, automated expiry reconciliation, and a professional security assessment. Expired vouchers remain in escrow until manually cancelled. A global mutex favors clarity over throughput. A real bank would need much stronger controls and independent review.
#   S e c u r e B a n k  
 