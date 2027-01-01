import { formatDate, formatNumber as n } from "./helpers";
import type { Language } from "./language";

type Rule = {
  /** Words that must still exist in the server's code. Missing when the message comes from a library. */
  source?: string;
  match: RegExp;
  say: (...found: string[]) => string;
};

const MOVEMENT: Record<string, string> = { CONSUMPTION: "Laga", RETURN: "Wapas", SCRAP: "Kharab" };

export const RULES: Rule[] = [
  {
    source: "This payment is already cancelled.",
    match: /^This payment is already cancelled/,
    say: () => "Yeh payment pehle hi cancel ho chuka hai.",
  },
  {
    source: "This name is already used.",
    match: /^This name is already used/,
    say: () => "Yeh naam pehle se hai. Doosra naam likho.",
  },
  {
    source: "A material's unit cannot be changed.",
    match: /^A material's unit cannot be changed/,
    say: () => "Maal ka naap badal nahi sakta. Isse band karo aur naya jodo.",
  },
  {
    match: /^(?:name|size_name): String should have at least 1 character/,
    say: () => "Naam likho.",
  },
  {
    source: "Too many wrong passwords. Try again in ",
    match: /^Too many wrong passwords\. Try again in (\d+) minute/,
    say: (minutes) => `Password bahut baar galat dala. ${minutes} minute baad phir se karo.`,
  },
  {
    source: "Current password is wrong.",
    match: /^Current password is wrong/,
    say: () => "Purana password galat hai.",
  },
  {
    source: "The new password must be different from the current one.",
    match: /^The new password must be different/,
    say: () => "Naya password purane se alag rakho.",
  },
  {
    source: "This password is a published example.",
    match: /This password is a published example/,
    say: () => "Yeh password sabko pata hai. Doosra rakho.",
  },
  {
    source: "Password cannot be longer than 72 bytes.",
    match: /Password cannot be longer than/,
    say: () => "Password bahut lamba hai.",
  },
  {
    source: "A PIN needs exactly 6 digits.",
    match: /^A PIN needs exactly 6 digits/,
    say: () => "PIN poore 6 number ka rakho.",
  },
  {
    source: "This PIN is too easy to guess.",
    match: /^This PIN is too easy to guess/,
    say: () => "Yeh PIN bahut aasan hai. Doosra rakho.",
  },
  {
    source: "Use a 6-digit PIN, or a password of at least 8 characters.",
    match: /^Use a 6-digit PIN/,
    say: () => "6 number ka PIN rakho, ya kam se kam 8 akshar ka password.",
  },
  {
    source: "An owner's password needs at least 8 characters",
    match: /^An owner's password needs/,
    say: () => "Malik ka password kam se kam 8 akshar ka rakho. Sirf number nahi chalega.",
  },
  {
    source: "A login name needs 2 to 30 letters or digits",
    match: /A login name needs 2 to 30/,
    say: () => "Login naam mein sirf English akshar ya number likho, bina space ke. Kam se kam 2.",
  },
  {
    source: "This login name is already taken.",
    match: /^This login name is already taken/,
    say: () => "Yeh login naam kisi aur ka hai. Doosra rakho.",
  },
  {
    source: "A database error occurred while processing the request.",
    match: /^A database error occurred/,
    say: () => "Kaam nahi hua. Thodi der baad phir se karo.",
  },
  {
    source: "Incorrect email or password",
    match: /^Incorrect email or password/,
    say: () => "Login naam ya password galat hai.",
  },
  {
    source: "Could not validate credentials",
    match: /^Could not validate credentials/,
    say: () => "Phir se login karo.",
  },
  {
    source: "Inactive user",
    match: /^(?:Inactive user|User account is inactive)/,
    say: () => "Aapka login band hai. Malik se baat karo.",
  },
  {
    source: "User does not have sufficient permissions.",
    match: /^User does not have sufficient permissions/,
    say: () => "Yeh kaam aap nahi kar sakte. Malik se baat karo.",
  },
  {
    source: "Insufficient warehouse stock for component '",
    match: /^Insufficient warehouse stock for component '(.+)'\. Available: ([\d.]+), Requested: ([\d.]+)/,
    say: (name, available, asked) => `Stock mein ${name} kam hai. Stock mein ${n(available)} hai, aapne ${n(asked)} maanga.`,
  },
  {
    source: "Outstanding balance is only ",
    match: /^Cannot process (\w+) of ([\d.]+)\. Outstanding balance is only (-?\d+(?:\.\d+)?)/,
    say: (type, asked, left) =>
      `${MOVEMENT[type] ?? type} mein ${n(asked)} nahi likh sakte. Karigar ke paas sirf ${n(left)} baaki hai.`,
  },
  {
    source: "Work entry already exists for worker '",
    match: /^Work entry already exists for worker '(.+)' on \S+ for operation '(.+)'/,
    say: (worker, operation) => `${worker} ka ${operation} is din pehle se save hai. Neeche list mein Badlo dabao.`,
  },
  {
    source: "No active work rate for operation '",
    match: /^No active work rate for operation '(.+)' in effect on (\d{4}-\d\d-\d\d)/,
    say: (operation, day) => `${formatDate(day)} ke liye ${operation} ka rate set nahi hai. Malik se bolo.`,
  },
  {
    source: "Cannot record work for inactive worker '",
    match: /^Cannot record work for inactive worker '(.+)'/,
    say: (worker) => `${worker} ab kaam par nahi hai.`,
  },
  {
    source: "Cannot record work for an inactive worker.",
    match: /^Cannot (?:record work for|issue material to) an inactive worker/,
    say: () => "Yeh karigar ab kaam par nahi hai.",
  },
  {
    source: "Cannot record work for inactive operation '",
    match: /^Cannot record work for inactive operation '(.+)'/,
    say: (operation) => `${operation} ka kaam band hai.`,
  },
  {
    source: "' does not match the unit '",
    match: /^Unit '(.+)' does not match the unit '(.+)' used for '(.+)'/,
    say: (wrong, right, name) => `${name} ${right} mein likha jaata hai, ${wrong} mein nahi.`,
  },
  {
    source: "No recipe has been set for this product size.",
    match: /^No recipe has been set/,
    say: () => "Is size mein kitna maal lagta hai, yeh set nahi hai. Malik se bolo.",
  },
  {
    source: "Segregation batch is already confirmed.",
    match: /^Segregation batch is already confirmed/,
    say: () => "Yeh maal pehle hi stock mein daal diya hai.",
  },
  {
    source: "Quality quantities total (",
    match: /^Quality quantities total \(([\d.]+),.*exceeds total produced quantity \(([\d.]+)\)/,
    say: (total, made) => `Zyada pieces likhe hain. Total ${n(total)} ho raha hai, lekin bane sirf ${n(made)} the.`,
  },
  {
    source: " KG is too much for this batch: ",
    match: /^Packing ([\d.]+) KG is too much for this batch: ([\d.]+) KG is already packed.*at most ([\d.]+) KG/,
    say: (added, packed, limit) =>
      `${n(added)} kg zyada hai. Is batch mein ${n(limit)} kg tak pack ho sakta hai, ${n(packed)} kg pehle se pack hai.`,
  },
  {
    source: "Stock adjustment would result in negative stock",
    match: /^Stock adjustment would result in negative stock/,
    say: () => "Aisa karne se stock zero se kam ho jayega.",
  },
  {
    source: " adjustment in status '",
    match: /^Cannot (?:approve|reject) adjustment in status/,
    say: () => "Is ginti ka jawab pehle hi de diya gaya hai.",
  },
  {
    source: "The last day is before the first day.",
    match: /^The last day is before the first day/,
    say: () => "Aakhri din pehle din se pehle hai. Dobara chuno.",
  },
  {
    source: "Choose 366 days or fewer.",
    match: /^Choose 366 days or fewer/,
    say: () => "366 din ya usse kam chuno.",
  },
  {
    source: "This file cannot be read.",
    match: /^This file cannot be read/,
    say: () => "Yeh file khul nahi rahi. .xlsx mein save karke phir se karo.",
  },
  {
    source: "This is not the app's Excel template.",
    match: /^This is not the app's Excel template/,
    say: () => "Yeh app wali Excel file nahi hai. Khaali file download karke usi mein bharo.",
  },
  {
    source: "The file is too large.",
    match: /^The file is too large/,
    say: () => "File bahut badi hai. 2 MB tak ki file do.",
  },
  {
    source: "Too many rows.",
    match: /^Too many rows/,
    say: () => "Ek sheet mein 1000 line tak hi bharo.",
  },
  {
    source: "Name is missing.",
    match: /^Name is missing/,
    say: () => "Naam nahi likha.",
  },
  {
    source: "Size is missing.",
    match: /^Size is missing/,
    say: () => "Size nahi likha.",
  },
  {
    source: "Repeated in this file.",
    match: /^Repeated in this file/,
    say: () => "Yeh file mein do baar hai.",
  },
  {
    source: "Date is not clear.",
    match: /^Date is not clear/,
    say: () => "Date samajh nahi aayi. Aise likho: 31/12/2026.",
  },
  {
    source: "Unit must be one of ",
    match: /^Unit must be one of (.+)\.$/,
    say: (units) => `Naap inme se likho: ${units}.`,
  },
  {
    source: "Piece weight must be a number above 0.",
    match: /^Piece weight must be a number above 0/,
    say: () => "Ek piece ka wazan 0 se zyada number mein likho.",
  },
  {
    source: "This text is too long.",
    match: /^This text is too long/,
    say: () => "Yeh bahut lamba likha hai. Chhota karo.",
  },
  {
    source: "This material is already saved with the unit ",
    match: /^This material is already saved with the unit (.+)\.$/,
    say: (unit) => `Yeh maal pehle se ${unit} mein save hai.`,
  },
  {
    source: "Excel changed this to a date.",
    match: /^Excel changed this to a date/,
    say: () => "Excel ne isse date bana diya. Cell ko Text karke dobara likho.",
  },
  {
    source: "A worker with this name is already in the app.",
    match: /^A worker with this name is already in the app/,
    say: () => "Is naam ka karigar pehle se app mein hai. Dono jagah ek hi phone number likho.",
  },
  {
    source: "Already in the app.",
    match: /^Already in the app/,
    say: () => "Pehle se app mein hai.",
  },
  {
    match: /should have no more than (\d+) decimal places/,
    say: (places) => `Point ke baad ${places} number tak hi likho.`,
  },
];

/** An error without a rule is shown as it came, never hidden. */
export function translateServerError(message: string, language: Language): string {
  if (language === "en") return message;
  for (const { match, say } of RULES) {
    const found = match.exec(message);
    if (found) return say(...found.slice(1));
  }
  return message;
}
