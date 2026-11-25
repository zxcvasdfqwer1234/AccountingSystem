 function addImportV3(cols, key) {
    const type = String(fixImport(cols[0]) || "");
    if (type === "journal") {
        const book = String(fixImport(cols[4]) || "");
        switch (book) {
            case "collections":
                jev = `${String(fixImport(cols[9]) || "")}${String(fixImport(cols[8]) || "")}`
                book_type = book;
                rem_id = addTempRem(key,"col");
                rem_type = "col";
                break;
            case "deposits":
                jev = `${String(fixImport(cols[9]) || "")}${String(fixImport(cols[8]) || "")}`
                book_type = book;
                rem_id = addTempRem(key,"dep");
                rem_type = "dep";
                break;
            case "ckdj":
                jev = `${String(fixImport(cols[7]) || "")}${String(fixImport(cols[6]) || "")}`
                book_type = String(fixImport(cols[5]) || "");
                rem_id = "";
                rem_type = "";
                break;
            default:
                jev = `${String(fixImport(cols[7]) || "")}${String(fixImport(cols[6]) || "")}`
                book_type = book;
                rem_id = "";
                rem_type = "";
        }

        let entries = String(fixImport(cols[25]) || "");
        if (rem_id) {
            entries = entries ? `${entries}|${rem_id}` : `|${rem_id}`
        }
        
        ImportState.journal[0][key] = key;                    // ID
        ImportState.journal[1][key] = String(fixImport(cols[2]) || "");;              // FUND
        ImportState.journal[2][key] = String(fixImport(cols[3]) || "");     // DATE
        ImportState.journal[3][key] = jev;     // JEV
        ImportState.journal[4][key] = "";     // JEV PREFIX
        ImportState.journal[5][key] = book_type;     // BOOK
        ImportState.journal[6][key] = String(fixImport(cols[5]) || "");     // BANK
        ImportState.journal[7][key] = "";     // RCD
        ImportState.journal[8][key] = "";     // RCD PREFIX ///UPDATE TO CASHFLOW
        ImportState.journal[9][key] = String(fixImport(cols[10]) || "");    // CHECK
        ImportState.journal[10][key] = "";   // CHECK PREFIX
        ImportState.journal[11][key] = String(fixImport(cols[12]) || "");   // DEPOSIT
        ImportState.journal[12][key] = String(fixImport(cols[13]) || "");   // PAYEE
        ImportState.journal[13][key] = String(fixImport(cols[14]) || "");   // OFFICE
        ImportState.journal[14][key] = String(fixImport(cols[15]) || "");   // PARTICULARS
        ImportState.journal[15][key] = String(fixImport(cols[16]) || "");   // BUDGET
        ImportState.journal[16][key] = String(fixImport(cols[17]) || "");   // CREATION
        ImportState.journal[17][key] = String(fixImport(cols[18]) || "");   // STATUS
        ImportState.journal[18][key] = String(fixImport(cols[19]) || "");   // PREPARER
        ImportState.journal[19][key] = String(fixImport(cols[20]) || "");   // POSITION
        ImportState.journal[20][key] = String(fixImport(cols[21]) || "");   // SIGNATORY
        ImportState.journal[21][key] = String(fixImport(cols[22]) || "");   // SIGNATORY POSITION
        ImportState.journal[22][key] = String(fixImport(cols[23]) || "");   // REFLECTED BOOK
        ImportState.journal[23][key] = String(fixImport(cols[24]) || "");   // REFLECTED BANK
        ImportState.journal[24][key] = "";                    // TRANSACTION
        ImportState.journal[25][key] = entries;   // ENTRIES
        ImportState.journal[26][key] = rem_id; //TEMP REMITTANCE
        ImportState.journal[27][key] = rem_type; //REM TYPE
        
        // unused
        ImportState.journal[28][key] = ""; //APPROVED STATUS
        ImportState.journal[29][key] = ""; //APPROVED DATE
        ImportState.journal[30][key] = ""; 
        ImportState.journal[31][key] = "";
        ImportState.journal[32][key] = "";
        ImportState.journal[33][key] = "";
        // test_exists
        ImportState.journal[34][key] = ""; //EXIST
    }

    else if (type === "entry") {
        const journalKey = String(fixImport(cols[2]) || "");
        const rem_id = ImportState.journal[26]?.[journalKey] || "";
        const rem_type = ImportState.journal[27]?.[journalKey] || "";
        prior_jev = `${String(fixImport(cols[8]) || "")}${String(fixImport(cols[9]) || "")}`

        ImportState.entry[0][key] = key;                      // ID
        ImportState.entry[1][key] = String(fixImport(cols[2]) || "");       // JOURNAL
        ImportState.entry[2][key] = String(fixImport(cols[3]) || "");       // SPECIAL
        ImportState.entry[3][key] = String(fixImport(cols[4]) || "");       // CASHFLOW
        ImportState.entry[4][key] = String(fixImport(cols[9]) || "");      // ACCOUNT
        ImportState.entry[5][key] = ""; //BANK
        ImportState.entry[6][key] = ""; //TAX
        ImportState.entry[7][key] = String(fixImport(cols[8]) || "");       // PRIOR
        ImportState.entry[8][key] = String(fixImport(cols[7]) || "");       // TAX SUBSIDIARY
        ImportState.entry[9][key] = String(fixImport(cols[7]) || "subsidiary");       // SUBSIDIARY
        ImportState.entry[10][key] = String(fixImport(cols[6]) || "INVENTORY");       // INVENTORY
        ImportState.entry[11][key] = String(fixImport(cols[5]) || "INVESTMENT"); //PROPERTY INVESTMENT
        ImportState.entry[12][key] = String(fixImport(cols[5]) || "PROPERTY");       // PROPERTY
        ImportState.entry[13][key] = String(fixImport(cols[5]) || "INTANGIBLE"); //INTANGIBLE
        ImportState.entry[14][key] = String(fixImport(cols[5]) || "BIO"); //BIO
        ImportState.entry[15][key] = String(fixImport(cols[5]) || "PROGRESS"); //PROGRESS
        ImportState.entry[16][key] = String(fixImport(cols[5]) || "OTHER_ASSETS"); //OTHER_ASSETS
        ImportState.entry[17][key] = prior_jev; //PRIOR_JEV
        ImportState.entry[18][key] = ""; //PARTICULARS
        ImportState.entry[19][key] = String(fixImport(cols[10]) || "");      // DEBIT
        ImportState.entry[20][key] = String(fixImport(cols[11]) || "");     // CREDIT
        ImportState.entry[21][key] = ""; //DEBIT FORMULA
        ImportState.entry[22][key] = ""; //CREDIT FORMULA
        ImportState.entry[23][key] = rem_id; // REMITTANCE
        ImportState.entry[24][key] = ""; // REM TYPE
        ImportState.entry[25][key] = ""; // REMITTANCE NUMBER
        ImportState.entry[26][key] = ""; // REMITTANCE NAME
        ImportState.entry[27][key] = ""; // 
        ImportState.entry[28][key] = ""; // 
        ImportState.entry[29][key] = ""; // 
        ImportState.entry[30][key] = ""; // 
        ImportState.entry[31][key] = String(fixImport(cols[12]) || "");     // CASH ENTRY
        ImportState.entry[32][key] = ""; // OR DATE
        ImportState.entry[33][key] = ""; // OR DESCRIPTION
        ImportState.entry[34][key] = ""; // OR NAME
        ImportState.entry[35][key] = ""; // OR NUMBER
    }
}