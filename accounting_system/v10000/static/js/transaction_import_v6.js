function addImportV6(cols, key) {
    const type = String(fixImportV5(cols[0]) || "");
    if (type === "journal") {
        const book = String(fixImportV5(cols[4]) || "");
        switch (book) {
            case "collections":
                jev = `${String(fixImportV5(cols[9]) || "")}${String(fixImportV5(cols[8]) || "")}`
                book_type = book;
                rem_id = addTempRem(key,"col");
                rem_type = "col";
                break;
            case "deposits":
                jev = `${String(fixImportV5(cols[9]) || "")}${String(fixImportV5(cols[8]) || "")}`
                book_type = book;
                rem_id = addTempRem(key,"dep");
                rem_type = "dep";
                break;
            case "ckdj":
                jev = `${String(fixImportV5(cols[7]) || "")}${String(fixImportV5(cols[6]) || "")}`
                book_type = String(fixImport(cols[5]) || "");
                rem_id = "";
                rem_type = "";
                break;
            default:
                jev = `${String(fixImportV5(cols[7]) || "")}${String(fixImportV5(cols[6]) || "")}`
                book_type = book;
                rem_id = "";
                rem_type = "";
        }

        let entries = String(fixImportV5(cols[26]) || "");
        if (rem_id) {
            entries = entries ? `|${rem_id}${entries}` : `|${rem_id}`
        }

        ImportState.journal[0][key] = key;                          // ID
        ImportState.journal[1][key] = String(fixImportV5(cols[2]) || "");  // FUND
        ImportState.journal[2][key] = String(fixImportV5(cols[3]) || "");  // DATE
        ImportState.journal[3][key] = jev;     // JEV
        ImportState.journal[4][key] = "";     // PREFIX
        ImportState.journal[5][key] = book_type;  // BOOK
        ImportState.journal[6][key] = String(fixImportV5(cols[5]) || "");  // BANK
        ImportState.journal[7][key] = "";     // RCD
        ImportState.journal[8][key] = "";     // RCD PREFIX
        ImportState.journal[9][key] = String(fixImportV5(cols[10]) || ""); // CHECK
        ImportState.journal[10][key] = "";   // CHECK PREFIX
        ImportState.journal[11][key] = String(fixImportV5(cols[12]) || ""); // DEPOSIT
        ImportState.journal[12][key] = String(fixImportV5(cols[13]) || ""); // PAYEE
        ImportState.journal[13][key] = String(fixImportV5(cols[14]) || ""); // OFFICE
        ImportState.journal[14][key] = String(fixImportV5(cols[15]) || ""); // PARTICULARS
        ImportState.journal[15][key] = String(fixImportV5(cols[16]) || ""); // BUDGET
        ImportState.journal[16][key] = String(fixImportV5(cols[17]) || ""); // CREATION
        ImportState.journal[17][key] = String(fixImportV5(cols[18]) || ""); // STATUS
        ImportState.journal[18][key] = String(fixImportV5(cols[19]) || ""); // PREPARER
        ImportState.journal[19][key] = String(fixImportV5(cols[20]) || ""); // POSITION
        ImportState.journal[20][key] = String(fixImportV5(cols[21]) || ""); // SIGNATORY
        ImportState.journal[21][key] = String(fixImportV5(cols[22]) || ""); // SIGNATORY POSITION
        ImportState.journal[22][key] = String(fixImportV5(cols[23]) || ""); // REFLECTED BOOK
        ImportState.journal[23][key] = String(fixImportV5(cols[24]) || ""); // REFLECTED BANK
        ImportState.journal[24][key] = String(fixImportV5(cols[25]) || ""); // TRANSACTION
        ImportState.journal[25][key] = entries; // ENTRIES
        ImportState.journal[26][key] = rem_id; //TEMP REMITTANCE
        ImportState.journal[27][key] = rem_type; //REM TYPE

        // unused
        ImportState.journal[28][key] = "";
        ImportState.journal[29][key] = "";
        ImportState.journal[30][key] = "";
        ImportState.journal[31][key] = "";
        ImportState.journal[32][key] = "";
        ImportState.journal[33][key] = "";
        // test_exists
        ImportState.journal[34][key] = ""; //EXIST
    }

    else if (type === "entry") {
        const journalKey = String(fixImportV5(cols[2]) || "");
        const rem_id = ImportState.journal[26]?.[journalKey] || "";
        const rem_type = ImportState.journal[27]?.[journalKey] || "";
        prior_jev = `${String(fixImportV5(cols[8]) || "")}${String(fixImportV5(cols[9]) || "")}`
        
        ImportState.entry[0][key] = key;                          // ID
        ImportState.entry[1][key] = String(fixImportV5(cols[2]) || ""); // JOURNAL
        ImportState.entry[2][key] = String(fixImportV5(cols[3]) || ""); // SPECIAL
        ImportState.entry[3][key] = String(fixImportV5(cols[4]) || ""); // CASHFLOW
        ImportState.entry[4][key] = String(fixImportV5(cols[9]) || ""); // ACCOUNT
        ImportState.entry[5][key] = ""; //BANK
        ImportState.entry[6][key] = ""; //TAX
        ImportState.entry[7][key] = String(fixImportV5(cols[8]) || ""); // PRIOR
        ImportState.entry[8][key] = String(fixImportV5(cols[7]) || ""); // TAX SUBSIDIARY
        ImportState.entry[9][key] = String(fixImportV5(cols[7]) || "SUBSIDIARY"); // SUBSIDIARY
        ImportState.entry[10][key] = String(fixImportV5(cols[6]) || "INVENTORY"); // INVENTORY
        ImportState.entry[11][key] = String(fixImportV5(cols[5]) || "INVESTMENT"); //PROPERTY INVESTMENT
        ImportState.entry[12][key] = String(fixImportV5(cols[5]) || "PROPERTY"); // PROPERTY
        ImportState.entry[13][key] = String(fixImportV5(cols[5]) || "INTANGIBLE"); //INTANGIBLE
        ImportState.entry[14][key] = String(fixImportV5(cols[5]) || "BIO"); //BIO
        ImportState.entry[15][key] = String(fixImportV5(cols[5]) || "PROGRESS"); //PROGRESS
        ImportState.entry[16][key] = String(fixImportV5(cols[5]) || "OTHER_ASSETS"); //OTHER_ASSETS
        ImportState.entry[17][key] = prior_jev; //PRIOR_JEV
        ImportState.entry[18][key] = ""; //PARTICULARS
        ImportState.entry[19][key] = String(fixImportV5(cols[10]) || ""); // DEBIT
        ImportState.entry[20][key] = String(fixImportV5(cols[11]) || ""); // CREDIT
        ImportState.entry[21][key] = "";
        ImportState.entry[22][key] = "";
        ImportState.entry[23][key] = rem_id; // REMITTANCE
        ImportState.entry[24][key] = ""; // REM TYPE
        ImportState.entry[25][key] = ""; // REMITTANCE NUMBER
        ImportState.entry[26][key] = ""; // REMITTANCE NAME
        ImportState.entry[27][key] = ""; //
        ImportState.entry[28][key] = String(fixImportV5(cols[14]) || ""); // PRIOR SET
        ImportState.entry[29][key] = ""; // PRIOR DATE
        ImportState.entry[30][key] = String(fixImportV5(cols[16]) || ""); // ACCOUNT TYPE
        ImportState.entry[31][key] = String(fixImportV5(cols[12]) || ""); // CASH
        ImportState.entry[32][key] = ""; // OR DATE
        ImportState.entry[33][key] = ""; // OR DESCRIPTION
        ImportState.entry[34][key] = ""; // OR NAME
        ImportState.entry[35][key] = ""; // OR NUMBER
    }
}

function addTempRem(journal,type) {
    let genCode;
    do {genCode = randomString(20);} while (ImportState.entry[0]?.[genCode]);
    key = String(genCode)

    let account = ""
    if (type === "col") {
        account = "Cash Collection Account"
    } else if (type === "dep") {
        account = "Bank Deposit Account"
    }

    ImportState.entry[0][key] = key;// ID
    ImportState.entry[1][key] = journal; // JOURNAL
    ImportState.entry[2][key] = ""; // SPECIAL
    ImportState.entry[3][key] = ""; // CASHFLOW
    ImportState.entry[4][key] = account; // ACCOUNT
    ImportState.entry[5][key] = ""; // BANK
    ImportState.entry[6][key] = ""; // TAX
    ImportState.entry[7][key] = ""; // PRIOR
    ImportState.entry[8][key] = ""; // TAX SUBSIDIARY
    ImportState.entry[9][key] = ""; // SUBSIDIARY
    ImportState.entry[10][key] = ""; // INVENTORY
    ImportState.entry[11][key] = ""; // PROPERTY INVESTMENT
    ImportState.entry[12][key] = ""; // PROPERTY
    ImportState.entry[13][key] = ""; // INTANGIBLE
    ImportState.entry[14][key] = ""; // BIO
    ImportState.entry[15][key] = ""; // PROGRESS
    ImportState.entry[16][key] = ""; // OTHER_ASSETS
    ImportState.entry[17][key] = ""; // PRIOR_JEV
    ImportState.entry[18][key] = ""; // PARTICULARS
    ImportState.entry[19][key] = ""; // DEBIT
    ImportState.entry[20][key] = ""; // CREDIT
    ImportState.entry[21][key] = ""; // DEBIT FORMULA
    ImportState.entry[22][key] = ""; // CREDIT FORMULA
    ImportState.entry[23][key] = key;  // REMITTANCE
    ImportState.entry[24][key] = type; // REM TYPE
    ImportState.entry[25][key] = ""; // REMITTANCE NUMBER
    ImportState.entry[26][key] = ""; // REMITTANCE NAME
    ImportState.entry[27][key] = ""; // 
    ImportState.entry[28][key] = ""; //
    ImportState.entry[29][key] = ""; //
    ImportState.entry[30][key] = ""; //
    ImportState.entry[31][key] = ""; //
    ImportState.entry[32][key] = ""; //
    ImportState.entry[33][key] = ""; //
    ImportState.entry[34][key] = ""; //
    ImportState.entry[35][key] = ""; //

    return genCode;
}