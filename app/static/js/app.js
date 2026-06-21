// ==========================================
// E2EE & Biometrics Chat Application Engine
// ==========================================

// Global Toast Notification Helper
function showToast(message, type = 'info') {
    $('.notification-toast').remove(); // Clear existing toasts
    const icon = type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : 'fa-info-circle';
    const toast = $(`
        <div class="notification-toast glass-panel ${type}">
            <i class="fas ${icon}"></i>
            <span>${message}</span>
        </div>
    `);
    $('body').append(toast);
    setTimeout(() => {
        toast.fadeOut(400, function() { $(this).remove(); });
    }, 4000);
}

// ==========================================
// CRYPTOGRAPHY UTILITIES (Web Crypto API)
// ==========================================

// Convert ArrayBuffer to Base64
function arrayBufferToBase64(buffer) {
    let binary = '';
    const bytes = new Uint8Array(buffer);
    const len = bytes.byteLength;
    for (let i = 0; i < len; i++) {
        binary += String.fromCharCode(bytes[i]);
    }
    return window.btoa(binary);
}

// Convert Base64 to ArrayBuffer
function base64ToArrayBuffer(base64) {
    const binary_string = window.atob(base64);
    const len = binary_string.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
        bytes[i] = binary_string.charCodeAt(i);
    }
    return bytes.buffer;
}

// String to Uint8Array helper
function stringToUint8Array(str) {
    return new TextEncoder().encode(str);
}

// Uint8Array to String helper
function uint8ArrayToString(arr) {
    return new TextDecoder().decode(arr);
}

// Generate RSA-OAEP 2048-bit key pair
async function generateRSAKeyPair() {
    const keyPair = await window.crypto.subtle.generateKey(
        {
            name: "RSA-OAEP",
            modulusLength: 2048,
            publicExponent: new Uint8Array([1, 0, 1]),
            hash: "SHA-256"
        },
        true,
        ["encrypt", "decrypt"]
    );

    const spki = await window.crypto.subtle.exportKey("spki", keyPair.publicKey);
    const pkcs8 = await window.crypto.subtle.exportKey("pkcs8", keyPair.privateKey);

    return {
        publicKeyPem: arrayBufferToBase64(spki),
        privateKeyPem: arrayBufferToBase64(pkcs8)
    };
}

// Import RSA Public Key from Base64 SPKI
async function importRSAPublicKey(spkiBase64) {
    return await window.crypto.subtle.importKey(
        "spki",
        base64ToArrayBuffer(spkiBase64),
        {
            name: "RSA-OAEP",
            hash: "SHA-256"
        },
        true,
        ["encrypt"]
    );
}

// Import RSA Private Key from Base64 PKCS8
async function importRSAPrivateKey(pkcs8Base64) {
    return await window.crypto.subtle.importKey(
        "pkcs8",
        base64ToArrayBuffer(pkcs8Base64),
        {
            name: "RSA-OAEP",
            hash: "SHA-256"
        },
        true,
        ["decrypt"]
    );
}

// Generate a random AES-256-GCM symmetric session key
async function generateAESKey() {
    return await window.crypto.subtle.generateKey(
        {
            name: "AES-GCM",
            length: 256
        },
        true,
        ["encrypt", "decrypt"]
    );
}

// Encrypt plaintext message with AES key
async function encryptAES(aesKey, plaintext) {
    const iv = window.crypto.getRandomValues(new Uint8Array(12)); // GCM IV is 12 bytes
    const encrypted = await window.crypto.subtle.encrypt(
        {
            name: "AES-GCM",
            iv: iv
        },
        aesKey,
        stringToUint8Array(plaintext)
    );

    return {
        ciphertextBase64: arrayBufferToBase64(encrypted),
        ivBase64: arrayBufferToBase64(iv)
    };
}

// Decrypt AES ciphertext
async function decryptAES(aesKey, ciphertextBase64, ivBase64) {
    const decrypted = await window.crypto.subtle.decrypt(
        {
            name: "AES-GCM",
            iv: new Uint8Array(base64ToArrayBuffer(ivBase64))
        },
        aesKey,
        base64ToArrayBuffer(ciphertextBase64)
    );

    return uint8ArrayToString(decrypted);
}

// Encrypt (wrap) raw AES session key with RSA Public Key
async function wrapAESKey(rsaPublicKey, aesKey) {
    const rawAesKey = await window.crypto.subtle.exportKey("raw", aesKey);
    const wrapped = await window.crypto.subtle.encrypt(
        {
            name: "RSA-OAEP"
        },
        rsaPublicKey,
        rawAesKey
    );
    return arrayBufferToBase64(wrapped);
}

// Decrypt (unwrap) AES session key using RSA Private Key
async function unwrapAESKey(rsaPrivateKey, wrappedAesKeyBase64) {
    const decryptedRaw = await window.crypto.subtle.decrypt(
        {
            name: "RSA-OAEP"
        },
        rsaPrivateKey,
        base64ToArrayBuffer(wrappedAesKeyBase64)
    );

    return await window.crypto.subtle.importKey(
        "raw",
        decryptedRaw,
        {
            name: "AES-GCM"
        },
        true,
        ["encrypt", "decrypt"]
    );
}

// Helper: Perform E2EE encryption for a chat message
async function encryptMessageForChat(recipientPublicKeyPem, senderPublicKeyPem, plaintext) {
    // 1. Generate new symmetric session key
    const aesKey = await generateAESKey();

    // 2. Encrypt text
    const encryptedData = await encryptAES(aesKey, plaintext);
    const encryptedMessageString = `${encryptedData.ivBase64}:${encryptedData.ciphertextBase64}`;

    // 3. Wrap AES key with recipient's public key
    const rxPublicKey = await importRSAPublicKey(recipientPublicKeyPem);
    const wrappedKeyRecipient = await wrapAESKey(rxPublicKey, aesKey);

    // 4. Wrap AES key with sender's public key (enables chat history decrypt)
    const txPublicKey = await importRSAPublicKey(senderPublicKeyPem);
    const wrappedKeySender = await wrapAESKey(txPublicKey, aesKey);

    const encryptedKeysJson = JSON.stringify({
        recipient: wrappedKeyRecipient,
        sender: wrappedKeySender
    });

    return {
        encrypted_message: encryptedMessageString,
        encrypted_aes_key: encryptedKeysJson
    };
}

// Helper: Decrypt E2EE message
async function decryptMessageForChat(userPrivateKeyPem, encrypted_message, encrypted_aes_key_json, isSender) {
    try {
        const keysObj = JSON.parse(encrypted_aes_key_json);
        const wrappedKeyBase64 = isSender ? keysObj.sender : keysObj.recipient;

        if (!wrappedKeyBase64) {
            return "[Decryption Error: Key package missing for your role]";
        }

        // 1. Split IV and Ciphertext
        const parts = encrypted_message.split(":");
        if (parts.length !== 2) return "[Decryption Error: Invalid message format]";
        const ivBase64 = parts[0];
        const ciphertextBase64 = parts[1];

        // 2. Unwrap AES key using user's private key
        const privateKey = await importRSAPrivateKey(userPrivateKeyPem);
        const aesKey = await unwrapAESKey(privateKey, wrappedKeyBase64);

        // 3. Decrypt message
        return await decryptAES(aesKey, ciphertextBase64, ivBase64);
    } catch (err) {
        console.error("Decryption failed:", err);
        return "[Decryption Error: Key mismatch or tampered message]";
    }
}

// ==========================================
// API REQUEST HELPER
// ==========================================
async function apiRequest(url, options = {}) {
    const token = localStorage.getItem("access_token");
    if (!options.headers) {
        options.headers = {};
    }
    
    // Attach authorization header if available
    if (token) {
        options.headers["Authorization"] = `Bearer ${token}`;
    }
    
    if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(options.body);
    }

    try {
        const response = await fetch(url, options);
        if (response.status === 401) {
            // Token expired or revoked
            localStorage.removeItem("access_token");
            localStorage.removeItem("username");
            if (window.location.pathname !== "/login" && window.location.pathname !== "/" && window.location.pathname !== "/register") {
                window.location.href = "/login";
            }
        }
        return response;
    } catch (error) {
        console.error("API error:", error);
        showToast("Network connection error", "error");
        throw error;
    }
}
