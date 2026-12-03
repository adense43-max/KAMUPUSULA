package tr.com.kamupusula

import android.os.Bundle
import android.content.Intent
import android.net.Uri
import android.app.Activity
import android.app.AlarmManager
import android.app.DatePickerDialog
import android.app.TimePickerDialog
import android.app.PendingIntent
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.pm.PackageManager
import android.Manifest
import android.os.Build
import android.widget.Toast
import java.util.Calendar
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.activity.compose.BackHandler
import androidx.compose.ui.Modifier
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.net.CookieHandler
import java.net.CookieManager
import java.net.CookiePolicy
import java.net.URI
import java.time.LocalDate
import java.time.temporal.ChronoUnit

private data class JobListing(
    val id: Int, val institution: String, val title: String, val description: String,
    val deadline: String?, val sourceUrl: String, val lastCheckedAt: String,
    val recruitmentType: String?, val vacancyCount: Int?, val applicationMethod: String?, val pdfUrl: String?,
    val city: String?, val institutionType: String?,
    val allowedEducation: List<String>, val allowedDepartments: List<String>, val allowedKpssTypes: List<String>, val minKpssScore: Double?
)
private data class ListingFlag(val icon: String, val label: String)

private fun listingFlags(title: String): List<ListingFlag> {
    val normalized = title.lowercase()
    return buildList {
        if (listOf("engelli", "özürlü").any { it in normalized }) {
            add(ListingFlag("♿", "Engelli"))
        }
        if (listOf("eski hükümlü", "eski hükümluler", "eski hükümlüler").any { it in normalized }) {
            add(ListingFlag("⚖️", "Eski hükümlü"))
        }
    }
}

private data class EligibilityResult(val status: String, val reasons: List<String>, val missing: List<String>, val disclaimer: String)
private sealed interface ListingState {
    data object Loading : ListingState
    data class Loaded(val listings: List<JobListing>, val sourceMessage: String? = null) : ListingState
    data class Failed(val message: String) : ListingState
    data object NotConfigured : ListingState
}
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KamuPusulaApp() }
    }
}

private const val REMINDER_CHANNEL = "kamupusula_reminders"

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            manager.createNotificationChannel(NotificationChannel(
                REMINDER_CHANNEL, "KamuPusula hatırlatmaları", NotificationManager.IMPORTANCE_DEFAULT
            ))
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val title = intent.getStringExtra("title") ?: "KamuPusula hatırlatması"
        val notification = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(context, REMINDER_CHANNEL)
        } else {
            Notification.Builder(context)
        }.setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Başvuru hatırlatması")
            .setContentText(title)
            .setAutoCancel(true)
            .build()
        manager.notify(intent.getIntExtra("listing_id", 0), notification)
    }
}

private fun scheduleLocalReminder(context: Context, listingId: Int, title: String, atMillis: Long) {
    val alarm = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    val intent = Intent(context, ReminderReceiver::class.java).apply {
        putExtra("listing_id", listingId)
        putExtra("title", title)
    }
    val pending = PendingIntent.getBroadcast(
        context, listingId, intent,
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )
    alarm.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, atMillis, pending)
    Toast.makeText(context, "Hatırlatıcı telefona kaydedildi.", Toast.LENGTH_LONG).show()
}
private fun apiBase() = BuildConfig.API_BASE_URL.trim().trimEnd('/')

private fun jsonStringList(json: JSONObject?, key: String): List<String> {
    val array = json?.optJSONArray(key) ?: return emptyList()
    return buildList { for (i in 0 until array.length()) add(array.optString(i)) }
}

private const val OFFICIAL_CATEGORY_URL =
    "https://www.ilan.gov.tr/ilan/tum-ilanlar/personel-alimi?currentPage=1&order=desc&field=publish_time&ats=5"
private const val OFFICIAL_ADS_API =
    "https://www.ilan.gov.tr/api/api/services/app/Ad/AdsByFilter"

private fun fetchOfficialDirectListings(query: String): List<JobListing> {
    val cookieManager = CookieManager(null, CookiePolicy.ACCEPT_ALL)
    val previousCookieHandler = CookieHandler.getDefault()
    try {
        // This fallback runs on the user's device, not from the blocked cloud server.
        CookieHandler.setDefault(cookieManager)
        val landing = (URL(OFFICIAL_CATEGORY_URL).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 12000
            readTimeout = 15000
            setRequestProperty("Accept", "text/html,application/xhtml+xml")
            setRequestProperty("Accept-Language", "tr-TR,tr;q=0.9,en;q=0.8")
        }
        val landingCode = landing.responseCode
        if (landingCode !in 200..299) throw IllegalStateException("Resmî kategori sayfası HTTP $landingCode")
        landing.inputStream.use { it.readBytes() }
        landing.disconnect()

        val xsrfToken = cookieManager.cookieStore.get(URI("https://www.ilan.gov.tr"))
            .firstOrNull { it.name.equals("XSRF-TOKEN", ignoreCase = true) }
            ?.value?.let { Uri.decode(it) }

        val listings = mutableListOf<JobListing>()
        var pageNumber = 1
        var totalCount = 500
        while (pageNumber <= 10 && listings.size < minOf(totalCount, 500)) {
            val requestBody = JSONObject()
                .put("keys", JSONObject()
                    .put("txv", JSONArray().put(73))
                    .put("currentPage", JSONArray().put(pageNumber)))
                .put("sorting", "publish_time desc")
                .put("skipCount", (pageNumber - 1) * 50)
                .put("maxResultCount", 50)

            val connection = (URL(OFFICIAL_ADS_API).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15000
                readTimeout = 20000
                doOutput = true
                setRequestProperty("Accept", "text/plain")
                setRequestProperty("Accept-Language", "tr-TR,tr;q=0.9,en;q=0.8")
                setRequestProperty("Content-Type", "application/json-patch+json")
                setRequestProperty("Origin", "https://www.ilan.gov.tr")
                setRequestProperty("Referer", OFFICIAL_CATEGORY_URL)
                if (!xsrfToken.isNullOrBlank()) setRequestProperty("X-XSRF-TOKEN", xsrfToken)
            }
            connection.outputStream.use { it.write(requestBody.toString().toByteArray(Charsets.UTF_8)) }
            val code = connection.responseCode
            val responseText = (if (code in 200..299) connection.inputStream else connection.errorStream)
                ?.bufferedReader()?.use { it.readText() }.orEmpty()
            connection.disconnect()
            if (code !in 200..299) throw IllegalStateException("ilan.gov.tr doğrudan API HTTP $code")

            val payload = JSONObject(responseText)
            val result = payload.optJSONObject("result")
                ?: throw IllegalStateException("Resmî API yanıtında result alanı bulunamadı")
            totalCount = result.optInt("totalCount", totalCount)
            val ads = result.optJSONArray("ads")
                ?: result.optJSONArray("items")
                ?: result.optJSONArray("data")
                ?: throw IllegalStateException("Resmî API yanıtında ilan listesi bulunamadı")
            if (ads.length() == 0) break

            for (index in 0 until ads.length()) {
                val item = ads.optJSONObject(index) ?: continue
                val rawUrl = item.optString("urlStr").trim()
                if (rawUrl.isBlank()) continue
                val sourceUrl = try {
                    if (rawUrl.startsWith("https://")) rawUrl
                    else URL(URL("https://www.ilan.gov.tr"), rawUrl).toString()
                } catch (_: Exception) { continue }
                if (!sourceUrl.startsWith("https://www.ilan.gov.tr/ilan/")) continue

                val title = item.optString("title", "ilan.gov.tr personel alımı ilanı")
                val institution = item.optString("advertiserName", "İlan sahibi kurum incelemede doğrulanacak")
                val city = item.optString("addressCityName").takeIf { it.isNotBlank() && it != "null" }
                val adNo = item.optString("adNo").takeIf { it.isNotBlank() && it != "null" }
                val published = item.optString("publishStartDate").takeIf { it.isNotBlank() && it != "null" }
                val sourceName = item.optString("adSourceName").takeIf { it.isNotBlank() && it != "null" }
                val education = mutableListOf<String>()
                val kpssTypes = mutableListOf<String>()
                val filterDescriptions = mutableListOf<String>()
                val filters = item.optJSONArray("adTypeFilters")
                if (filters != null) for (filterIndex in 0 until filters.length()) {
                    val filter = filters.optJSONObject(filterIndex) ?: continue
                    val key = filter.optString("key")
                    val value = filter.optString("value")
                    if (key.isNotBlank() && value.isNotBlank()) {
                        filterDescriptions.add("$key: $value")
                        if (key.contains("eğitim", true) || key.contains("öğrenim", true)) education.add(value)
                        if (key.contains("KPSS", true)) {
                            Regex("P\\d{1,3}", RegexOption.IGNORE_CASE).findAll(value)
                                .forEach { kpssTypes.add(it.value.uppercase()) }
                        }
                    }
                }
                val details = listOfNotNull(
                    adNo?.let { "İlan No: $it" },
                    published?.let { "Yayın tarihi: $it" },
                    filterDescriptions.takeIf { it.isNotEmpty() }?.joinToString(" | ")
                )
                val description = (details + "Resmî ilan bağlantısı; başvuru şartlarını orijinal metinden kontrol edin.")
                    .joinToString(" | ")
                val fallbackId = (adNo ?: sourceUrl).hashCode() and Int.MAX_VALUE
                val id = item.optInt("id", item.optInt("adId", fallbackId)).takeIf { it > 0 } ?: fallbackId
                if (query.isBlank() || title.contains(query, true) || institution.contains(query, true) ||
                    description.contains(query, true)) {
                    listings.add(JobListing(
                        id, institution, title, description, null, sourceUrl,
                        java.time.Instant.now().toString(), sourceName, null, null, null, city, null,
                        education.distinct(), emptyList(), kpssTypes.distinct(), null
                    ))
                }
            }
            if (ads.length() < 50) break
            pageNumber++
        }
        if (listings.isEmpty()) {
            throw IllegalStateException("Resmî API yanıt verdi ancak Personel Alımı için ilan kaydı döndürmedi.")
        }
        return listings
    } finally {
        CookieHandler.setDefault(previousCookieHandler)
    }
}

private suspend fun fetchListings(query: String): ListingState = withContext(Dispatchers.IO) {
    val base = apiBase()
    var backendMessage: String? = null
    if (base.isNotBlank()) {
        var connection: HttpURLConnection? = null
        try {
            val encoded = URLEncoder.encode(query.trim(), "UTF-8")
            val suffix = if (encoded.isBlank()) "" else "?q=$encoded"
            connection = (URL("$base/listings$suffix").openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"; connectTimeout = 10000; readTimeout = 15000
                setRequestProperty("Accept", "application/json")
            }
            val code = connection.responseCode
            if (code !in 200..299) {
                backendMessage = "KamuPusula sunucusu HTTP $code döndürdü."
            } else {
                val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
                val serverListings = buildList {
                    for (i in 0 until json.length()) {
                        val item = json.getJSONObject(i)
                        add(JobListing(item.optInt("id"), item.optString("institution", "Kamu kurumu"),
                            item.optString("title", "Başlıksız ilan"), item.optString("description", ""),
                            item.optString("deadline").takeIf { it.isNotBlank() && it != "null" },
                            item.optString("source_url", ""), item.optString("last_checked_at", ""),
                            item.optString("recruitment_type").takeIf { it.isNotBlank() && it != "null" },
                            item.optInt("vacancy_count").takeIf { it > 0 },
                            item.optString("application_method").takeIf { it.isNotBlank() && it != "null" },
                            item.optString("pdf_url").takeIf { it.isNotBlank() && it != "null" },
                            item.optString("city").takeIf { it.isNotBlank() && it != "null" },
                            item.optString("institution_type").takeIf { it.isNotBlank() && it != "null" },
                            jsonStringList(item.optJSONObject("eligibility_rules"), "education_levels"),
                            jsonStringList(item.optJSONObject("eligibility_rules"), "departments"),
                            jsonStringList(item.optJSONObject("eligibility_rules"), "kpss_score_types"),
                            item.optJSONObject("eligibility_rules")?.let { rules ->
                                if (rules.has("kpss_min_score")) rules.optDouble("kpss_min_score") else null
                            }))
                    }
                }
                if (serverListings.isNotEmpty()) return@withContext ListingState.Loaded(serverListings)
                backendMessage = "KamuPusula sunucusunda henüz onaylı ilan yok."
            }
        } catch (e: Exception) {
            backendMessage = e.localizedMessage ?: "KamuPusula sunucusuna bağlanılamadı."
        } finally {
            connection?.disconnect()
        }
    }

    try {
        val directListings = fetchOfficialDirectListings(query)
        ListingState.Loaded(
            directListings,
            "İlanlar telefonunun internet bağlantısıyla ilan.gov.tr resmî kaynağından doğrudan alındı."
        )
    } catch (e: Exception) {
        val directMessage = e.localizedMessage ?: "ilan.gov.tr doğrudan erişimi başarısız."
        ListingState.Failed(
            listOfNotNull(backendMessage, directMessage).joinToString(" ")
                .ifBlank { "KamuPusula ilan kaynağına şu anda erişilemiyor." }
        )
    }
}

private suspend fun checkEligibility(id: Int, profile: JSONObject): Result<EligibilityResult> = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext Result.failure(IllegalStateException("Sunucu adresi henüz ayarlanmadı."))
    var connection: HttpURLConnection? = null
    try {
        connection = (URL("$base/listings/$id/eligibility").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"; connectTimeout = 10000; readTimeout = 15000; doOutput = true
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
            setRequestProperty("Accept", "application/json")
        }
        connection.outputStream.use { it.write(profile.toString().toByteArray(Charsets.UTF_8)) }
        val code = connection.responseCode
        val stream = if (code in 200..299) connection.inputStream else connection.errorStream
        val body = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
        if (code !in 200..299) throw IllegalStateException("Sunucu yanıtı: HTTP $code")
        val json = JSONObject(body)
        fun array(name: String) = buildList {
            val values = json.optJSONArray(name) ?: return@buildList
            for (i in 0 until values.length()) add(values.optString(i))
        }
        Result.success(EligibilityResult(json.optString("status"), array("reasons"), array("missing_data"), json.optString("disclaimer")))
    } catch (e: Exception) {
        Result.failure(e)
    } finally { connection?.disconnect() }
}

@Composable
private fun KamuPusulaApp() {
    val context = LocalContext.current
    var searchText by remember { mutableStateOf("") }
    val localPrefs = remember { context.getSharedPreferences("kamupusula_local", android.content.Context.MODE_PRIVATE) }
    var darkMode by remember { mutableStateOf(localPrefs.getBoolean("dark_mode", false)) }
    var profileCity by remember { mutableStateOf(localPrefs.getString("profile_city", "") ?: "") }
    var cityFilter by remember { mutableStateOf(localPrefs.getString("profile_city", "") ?: "") }
    var institutionFilter by remember { mutableStateOf(localPrefs.getString("institution_filter", "") ?: "") }
    var profileEducation by remember { mutableStateOf(localPrefs.getString("profile_education", "") ?: "") }
    var profileDepartment by remember { mutableStateOf(localPrefs.getString("profile_department", "") ?: "") }
    var profileKpssType by remember { mutableStateOf(localPrefs.getString("profile_kpss_type", "") ?: "") }
    var profileKpssYear by remember { mutableStateOf(localPrefs.getString("profile_kpss_year", "") ?: "") }
    var profileKpssScore by remember { mutableStateOf(localPrefs.getString("profile_kpss_score", "") ?: "") }
    var profileBirthDate by remember { mutableStateOf(localPrefs.getString("profile_birth_date", "") ?: "") }
    var refreshKey by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf<JobListing?>(null) }
    var birthDate by remember { mutableStateOf("") }
    var education by remember { mutableStateOf("") }
    var department by remember { mutableStateOf("") }
    var kpssType by remember { mutableStateOf("") }
    var kpssYear by remember { mutableStateOf("") }
    var kpssScore by remember { mutableStateOf("") }
    var result by remember { mutableStateOf<EligibilityResult?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var evaluating by remember { mutableStateOf(false) }
    var showClearConfirm by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val state by produceState<ListingState>(ListingState.Loading, searchText, refreshKey) {
        value = ListingState.Loading
        value = fetchListings(searchText)
    }
    val navy = androidx.compose.ui.graphics.Color(0xFF1B2333)
    val muted = if (darkMode) androidx.compose.ui.graphics.Color(0xFFD0D5DD) else androidx.compose.ui.graphics.Color(0xFF5B6475)
    val brand = androidx.compose.ui.graphics.Color(0xFF2456E5)
    val page = androidx.compose.ui.graphics.Color(0xFFF4F6FB)
    var selectedTab by remember { mutableStateOf(if (localPrefs.getBoolean("profile_completed", false)) "İlanlar" else "Profil") }
    MaterialTheme(
        colorScheme = if (darkMode) darkColorScheme(
            primary = androidx.compose.ui.graphics.Color(0xFF9CB4FF),
            background = androidx.compose.ui.graphics.Color(0xFF101828),
            surface = androidx.compose.ui.graphics.Color(0xFF1D2939),
            onBackground = androidx.compose.ui.graphics.Color(0xFFF2F4F7),
            onSurface = androidx.compose.ui.graphics.Color(0xFFF2F4F7),
            surfaceVariant = androidx.compose.ui.graphics.Color(0xFF344054),
            onSurfaceVariant = androidx.compose.ui.graphics.Color(0xFFD0D5DD)
        ) else lightColorScheme(primary = brand, background = page, surface = androidx.compose.ui.graphics.Color.White,
            onBackground = navy, onSurface = navy)
    ) {
        Scaffold(
            containerColor = if (darkMode) MaterialTheme.colorScheme.background else page,
            bottomBar = {
                if (selected == null) NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                    listOf("İlanlar", "Kayıtlı", "Profil").forEach { tab ->
                        NavigationBarItem(
                            selected = selectedTab == tab,
                            onClick = { selectedTab = tab },
                            icon = { Text(when(tab) { "İlanlar" -> "⌂"; "Kayıtlı" -> "♡"; else -> "◉" }) },
                            label = { Text(tab) }
                        )
                    }
                }
            }
        ) { padding ->
            Column(
                Modifier.fillMaxSize().padding(padding)
                    .padding(horizontal = 20.dp)
            ) {
                if (selected != null) {
                    ListingDetailPage(
                        listing = selected!!,
                        profile = buildProfileJson(profileBirthDate, profileEducation, profileDepartment, profileKpssType, profileKpssYear, profileKpssScore),
                        localPrefs = localPrefs,
                        onBack = { selected = null }
                    )
                } else {
                Spacer(Modifier.height(28.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column {
                        Text(
                            when (selectedTab) {
                                "Kayıtlı" -> "Kayıtlı ilanlar"
                                "Profil" -> "Kişisel profil"
                                else -> "Merhaba"
                            },
                            style = MaterialTheme.typography.headlineMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onBackground
                        )
                        Text(
                            when (selectedTab) {
                                "Kayıtlı" -> "Kaydettiğin fırsatları takip et"
                                "Profil" -> "Sana uygun ilanları bulalım"
                                else -> "Sana uygun yeni ilanlar"
                            },
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    TextButton(onClick = { darkMode = !darkMode; localPrefs.edit().putBoolean("dark_mode", darkMode).apply() }) {
                        Text(if (darkMode) "Açık mod" else "Koyu mod")
                    }
                }
                Spacer(Modifier.height(18.dp))
                if (selectedTab == "Profil") {
                    Column(
                        Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Text("İlan tercihlerin", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Text("İlk kullanım profilini oluştur. Bilgiler bu cihazda saklanır; eksik ilan şartları kesin uygunluk sayılmaz.",
                            style = MaterialTheme.typography.bodySmall, color = muted)
                        OutlinedTextField(cityFilter, { cityFilter = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("Şehir") }, placeholder = { Text("İstanbul") })
                        OutlinedTextField(institutionFilter, { institutionFilter = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("Kurum adı filtresi") }, placeholder = { Text("Belediye, üniversite…") })
                        OutlinedTextField(profileEducation, { profileEducation = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("Eğitim düzeyi") }, placeholder = { Text("Lise / Ön lisans / Lisans") })
                        OutlinedTextField(profileDepartment, { profileDepartment = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("Bölüm") })
                        OutlinedTextField(profileKpssType, { profileKpssType = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("KPSS puan türü") }, placeholder = { Text("P3, P93, P94…") })
                        OutlinedTextField(profileKpssYear, { profileKpssYear = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("KPSS sınav yılı") }, placeholder = { Text("2024") })
                        OutlinedTextField(profileKpssScore, { profileKpssScore = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("KPSS puanın") }, placeholder = { Text("82,50") })
                        OutlinedTextField(profileBirthDate, { profileBirthDate = it }, modifier = Modifier.fillMaxWidth(),
                            singleLine = true, label = { Text("Doğum tarihi (YYYY-AA-GG)") })
                        Button(onClick = {
                            localPrefs.edit().putString("profile_city", cityFilter.trim())
                                .putString("institution_filter", institutionFilter.trim())
                                .putString("profile_education", profileEducation.trim())
                                .putString("profile_department", profileDepartment.trim())
                                 .putString("profile_kpss_type", profileKpssType.trim())
                                .putString("profile_kpss_year", profileKpssYear.trim())
                                .putString("profile_kpss_score", profileKpssScore.trim())
                                .putString("profile_birth_date", profileBirthDate.trim())
                                .putBoolean("profile_completed", true).apply()
                            profileCity = cityFilter.trim()
                            Toast.makeText(context, "Kişisel filtrelerin kaydedildi.", Toast.LENGTH_SHORT).show()
                            selectedTab = "İlanlar"
                            refreshKey++
                        }, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(14.dp)) {
                            Text("Profilimi kaydet ve ilanları filtrele")
                        }
                        OutlinedButton(onClick = { showClearConfirm = true }, modifier = Modifier.fillMaxWidth()) {
                            Text("Cihazımdaki verileri sil")
                        }
                    }
                } else {
                    OutlinedTextField(
                        searchText, { searchText = it }, modifier = Modifier.fillMaxWidth(),
                        singleLine = true, label = { Text("Kurum veya pozisyon ara") },
                        shape = RoundedCornerShape(14.dp)
                    )
                    Spacer(Modifier.height(12.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf(cityFilter, institutionFilter, profileEducation).filter { it.isNotBlank() }.take(3).forEach { chip ->
                            Surface(color = brand, shape = RoundedCornerShape(50)) {
                                Text(chip, Modifier.padding(horizontal = 12.dp, vertical = 7.dp),
                                    color = androidx.compose.ui.graphics.Color.White,
                                    style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold)
                            }
                        }
                        if (cityFilter.isBlank() && institutionFilter.isBlank() && profileEducation.isBlank()) {
                            TextButton(onClick = { selectedTab = "Profil" }) { Text("Filtre ekle +") }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(if (selectedTab == "Kayıtlı") "Kaydedilen ilanlar" else "Yayımlanmış ilanlar",
                            style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
                        TextButton(onClick = { refreshKey++ }) { Text("Yenile") }
                    }
                    when (val current = state) {
                        ListingState.Loading -> {
                            LinearProgressIndicator(Modifier.fillMaxWidth())
                            Text("İlanlar yükleniyor…", color = muted)
                        }
                        ListingState.NotConfigured -> InfoPanel("Sunucu bağlantısı henüz ayarlanmadı",
                            "API adresi tanımlandığında onaylanmış gerçek ilanlar burada listelenecek. Örnek ilan gösterilmiyor.")
                        is ListingState.Failed -> InfoPanel("İlanlar alınamadı", current.message) { refreshKey++ }
                        is ListingState.Loaded -> {
                            current.sourceMessage?.let { Text(it, color = muted, style = MaterialTheme.typography.bodySmall) }
                            val favoriteIds = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
                            val filtered = current.listings.filter { item ->
                                (selectedTab != "Kayıtlı" || favoriteIds.contains(item.id.toString())) &&
                                (cityFilter.isBlank() || (!item.city.isNullOrBlank() && item.city.contains(cityFilter.trim(), ignoreCase = true))) &&
                                (institutionFilter.isBlank() || item.institution.contains(institutionFilter.trim(), ignoreCase = true)) &&
                                (profileEducation.isBlank() || item.allowedEducation.any { it.equals(profileEducation.trim(), ignoreCase = true) }) &&
                                (profileDepartment.isBlank() || item.allowedDepartments.any { it.equals(profileDepartment.trim(), ignoreCase = true) }) &&
                                (profileKpssType.isBlank() || item.allowedKpssTypes.any { it.equals(profileKpssType.trim(), ignoreCase = true) }) &&
                                (profileKpssScore.isBlank() || (item.minKpssScore != null && (profileKpssScore.replace(',', '.').toDoubleOrNull() ?: 0.0) >= item.minKpssScore))
                            }
                            if (filtered.isEmpty()) {
                                InfoPanel(
                                    if (selectedTab == "Kayıtlı") "Henüz kayıtlı ilan yok" else "Bu filtrelerle ilan bulunamadı",
                                    if (selectedTab == "Kayıtlı") "Beğendiğin ilanları detay sayfasından kaydedebilirsin."
                                    else "Profilindeki şehir veya kurum tercihlerini değiştirebilir ya da filtreleri temizleyebilirsin.",
                                    if (selectedTab == "Kayıtlı") ({ selectedTab = "İlanlar" }) else ({ selectedTab = "Profil" })
                                )
                            } else {
                                Text("${filtered.size} ilan bulundu", style = MaterialTheme.typography.labelMedium, color = muted)
                                LazyColumn(
                                    modifier = Modifier.weight(1f),
                                    contentPadding = PaddingValues(top = 8.dp, bottom = 16.dp),
                                    verticalArrangement = Arrangement.spacedBy(12.dp)
                                ) {
                                    items(filtered, key = { it.id }) { listing ->
                                        Card(
                                            modifier = Modifier.fillMaxWidth().clickable {
                                                selected = listing; result = null; error = null
                                            },
                                            shape = RoundedCornerShape(18.dp),
                                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                                            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
                                        ) {
                                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(9.dp)) {
                                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                    Surface(color = MaterialTheme.colorScheme.primaryContainer,
                                                        shape = RoundedCornerShape(9.dp), modifier = Modifier.size(38.dp)) {
                                                        Box(contentAlignment = androidx.compose.ui.Alignment.Center) {
                                                            Text(institutionInitials(listing.institution), fontWeight = FontWeight.Bold,
                                                                color = MaterialTheme.colorScheme.onPrimaryContainer)
                                                        }
                                                    }
                                                    Text(listing.institution, style = MaterialTheme.typography.labelMedium,
                                                        color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f), maxLines = 1)
                                                    listing.deadline?.let { deadline ->
                                                        val days = runCatching { ChronoUnit.DAYS.between(LocalDate.now(), LocalDate.parse(deadline.take(10))) }.getOrNull()
                                                        val bg = when { days == null -> androidx.compose.ui.graphics.Color(0xFFE6E9F0)
                                                            days <= 3 -> androidx.compose.ui.graphics.Color(0xFFFEE4E2)
                                                            days <= 14 -> androidx.compose.ui.graphics.Color(0xFFFEF0C7)
                                                            else -> androidx.compose.ui.graphics.Color(0xFFD1FADF) }
                                                        val fg = when { days == null -> muted; days <= 3 -> androidx.compose.ui.graphics.Color(0xFFB42318)
                                                            days <= 14 -> androidx.compose.ui.graphics.Color(0xFF9A5B00)
                                                            else -> androidx.compose.ui.graphics.Color(0xFF05603A) }
                                                        Surface(color = bg, shape = RoundedCornerShape(50)) {
                                                            Text(deadlineCountdown(deadline)?.replace("Son başvuruya ", "")?.replace("Son başvuru ", "") ?: deadline,
                                                                Modifier.padding(horizontal = 9.dp, vertical = 5.dp), color = fg,
                                                                style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold)
                                                        }
                                                    }
                                                }
                                                Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                                                    horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                                    Text(listing.title, modifier = Modifier.weight(1f),
                                                        style = MaterialTheme.typography.titleMedium,
                                                        fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurface)
                                                    listingFlags(listing.title).forEach { flag ->
                                                        Surface(color = MaterialTheme.colorScheme.secondaryContainer,
                                                            shape = RoundedCornerShape(8.dp)) {
                                                            Row(Modifier.padding(horizontal = 7.dp, vertical = 5.dp),
                                                                verticalAlignment = androidx.compose.ui.Alignment.CenterVertically,
                                                                horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                                                                Text(flag.icon)
                                                                Text(flag.label, style = MaterialTheme.typography.labelSmall,
                                                                    fontWeight = FontWeight.SemiBold)
                                                            }
                                                        }
                                                    }
                                                }
                                                Text(
                                                    listOfNotNull(listing.city, listing.recruitmentType).joinToString(" · ").ifBlank { "Resmî ilan" },
                                                    style = MaterialTheme.typography.bodySmall, color = muted
                                                )
                                                listing.vacancyCount?.let {
                                                    Text("Kontenjan: $it kişi", style = MaterialTheme.typography.labelSmall, color = muted)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
                }
        }
        if (showClearConfirm) {
            AlertDialog(
                onDismissRequest = { showClearConfirm = false },
                title = { Text("Telefondaki veriler silinsin mi?") },
                text = { Text("Kaydedilmiş filtre profilin, favorilerin, başvuru işaretlerin ve notların bu cihazdan silinir. Bu işlem geri alınamaz.") },
                confirmButton = {
                    TextButton(onClick = {
                        localPrefs.edit().clear().apply()
                        cityFilter = ""; institutionFilter = ""; profileEducation = ""
                        profileDepartment = ""; profileKpssType = ""; profileCity = ""
                        showClearConfirm = false
                        refreshKey++
                        Toast.makeText(context, "Bu cihazdaki KamuPusula verileri silindi.", Toast.LENGTH_LONG).show()
                    }) { Text("Sil") }
                },
                dismissButton = { TextButton(onClick = { showClearConfirm = false }) { Text("Vazgeç") } }
            )
        }

    }
}


private fun buildProfileJson(birthDate: String, education: String, department: String, kpssType: String, kpssYear: String, kpssScore: String): JSONObject {
    val profile = JSONObject()
    if (birthDate.isNotBlank()) profile.put("birth_date", birthDate.trim())
    if (education.isNotBlank()) profile.put("education_level", education.trim())
    if (department.isNotBlank()) profile.put("department", department.trim())
    if (kpssType.isNotBlank() && kpssYear.isNotBlank() && kpssScore.isNotBlank()) {
        val score = JSONObject()
        if (kpssType.isNotBlank()) score.put("score_type", kpssType.trim())
        if (kpssYear.isNotBlank()) score.put("exam_year", kpssYear.trim().toIntOrNull() ?: -1)
        if (kpssScore.isNotBlank()) score.put("score", kpssScore.trim().replace(',', '.').toDoubleOrNull() ?: -1.0)
        profile.put("kpss_scores", JSONArray().put(score))
    }
    return profile
}

private fun institutionInitials(name: String): String =
    name.split(" ").filter { it.isNotBlank() }.take(2).mapNotNull { it.firstOrNull()?.uppercaseChar() }.joinToString("").take(2).ifBlank { "KP" }

@Composable
private fun ListingDetailPage(listing: JobListing, profile: JSONObject, localPrefs: android.content.SharedPreferences, onBack: () -> Unit) {
    val context = LocalContext.current
    var result by remember(listing.id) { mutableStateOf<EligibilityResult?>(null) }
    var error by remember(listing.id) { mutableStateOf<String?>(null) }
    var loading by remember(listing.id) { mutableStateOf(true) }
    LaunchedEffect(listing.id, profile.toString()) {
        loading = true
        val checked = checkEligibility(listing.id, profile)
        checked.onSuccess { result = it }.onFailure { error = it.localizedMessage ?: "Uygunluk kontrol edilemedi." }
        loading = false
    }
    BackHandler(onBack = onBack)
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = onBack) { Text("← İlanlara dön") }
            Text("İlan detayı", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
        }
        Text(listing.title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.size(48.dp)) {
                Box(contentAlignment = androidx.compose.ui.Alignment.Center) {
                    Text(institutionInitials(listing.institution), fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onPrimaryContainer)
                }
            }
            Column {
                Text(listing.institution, fontWeight = FontWeight.SemiBold)
                Text("İlan sahibi kurum", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer)) {
            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Uygunluk ön değerlendirmesi", fontWeight = FontWeight.Bold)
                val label = when {
                    loading -> "Kontrol ediliyor…"
                    result?.status == "eligible" -> "✓ Uygun"
                    result?.status == "ineligible" -> "✕ Uygun değil"
                    else -> "⚠ Kontrol şartı gerekli"
                }
                Text(label, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                result?.reasons?.forEach { Text("• $it") }
                result?.missing?.forEach { Text("Kontrol şartı gerekli: $it") }
                Text(result?.disclaimer ?: "İlan PDF'sindeki şartlar ve kullanıcı profili karşılaştırılır. Resmî ilan metni esastır.",
                    style = MaterialTheme.typography.bodySmall)
            }
        }
        Card {
            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                listing.city?.let { Text("Şehir: $it") }
                listing.recruitmentType?.let { Text("Alım türü: $it") }
                listing.vacancyCount?.let { Text("Kontenjan: $it kişi") }
                listing.minKpssScore?.let { Text("En düşük KPSS puanı: $it") }
                listing.deadline?.let { Text("Son başvuru: $it") }
            }
        }
        Text("İlan özeti", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        Text(listing.description.ifBlank { "İlanın ayrıntılı metni henüz çıkarılamadı. Resmî ilanı ve PDF belgesini inceleyin." })
        Text("Başvuru bilgileri", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        listing.applicationMethod?.let { Text(it) }
        Text("Güvenlik uyarısı: Başvuruyu yalnızca resmî kurum bağlantısından yapın. Ödeme isteyen şüpheli ilanlara dikkat edin.",
            color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        listing.pdfUrl?.let { pdf ->
            Button(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(pdf))) } }, modifier = Modifier.fillMaxWidth()) {
                Text("Resmî ilan PDF'sini aç")
            }
        }
        OutlinedButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(listing.sourceUrl))) } }, modifier = Modifier.fillMaxWidth()) {
            Text("ilan.gov.tr üzerinde aç")
        }
        val key = listing.id.toString()
        val favorites = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
        val favorite = favorites.contains(key)
        OutlinedButton(onClick = {
            val updated = favorites.toMutableSet()
            if (favorite) updated.remove(key) else if (updated.size < 2) updated.add(key)
            localPrefs.edit().putStringSet("favorite_ids", updated).apply()
        }, modifier = Modifier.fillMaxWidth()) { Text(if (favorite) "Kaydedilenlerden çıkar" else "İlanı kaydet") }
        Spacer(Modifier.height(24.dp))
    }
}


@Composable
private fun InfoPanel(title: String, message: String, action: (() -> Unit)? = null) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(6.dp)); Text(message)
            action?.let { TextButton(onClick = it) { Text("Tekrar dene") } }
        }
    }
}


private fun deadlineCountdown(value: String): String? {
    return try {
        val date = LocalDate.parse(value.take(10))
        val days = ChronoUnit.DAYS.between(LocalDate.now(), date)
        when {
            days < 0 -> "Başvuru süresi ${-days} gün önce sona erdi"
            days == 0L -> "Son başvuru bugün"
            days == 1L -> "Son başvuruya 1 gün kaldı"
            else -> "Son başvuruya $days gün kaldı"
        }
    } catch (_: Exception) { null }
}
