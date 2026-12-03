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
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import java.util.concurrent.TimeUnit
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
    val deadline: String?, val announcementStartDate: String?, val applicationStartDate: String?, val applicationEndDate: String?,
    val positions: List<String>, val sourceUrl: String, val lastCheckedAt: String,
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
        val constraints = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val request = PeriodicWorkRequestBuilder<NewListingsWorker>(15, TimeUnit.MINUTES)
            .setConstraints(constraints).build()
        WorkManager.getInstance(this).enqueueUniquePeriodicWork(
            "kamupusula_new_listing_check", ExistingPeriodicWorkPolicy.KEEP, request
        )
    }
}

class NewListingsWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result {
        val prefs = applicationContext.getSharedPreferences("kamupusula_local", Context.MODE_PRIVATE)
        if (!prefs.getBoolean("new_listing_notifications", false)) return Result.success()
        var connection: HttpURLConnection? = null
        return try {
            val base = BuildConfig.API_BASE_URL.trim().trimEnd('/')
            connection = (URL("$base/listings").openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"; connectTimeout = 10000; readTimeout = 20000
                setRequestProperty("Accept", "application/json")
            }
            if (connection.responseCode !in 200..299) return Result.retry()
            val array = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
            val currentIds = buildSet { for (i in 0 until array.length()) add(array.getJSONObject(i).optInt("id").toString()) }
            val previousIds = prefs.getStringSet("known_listing_ids", emptySet())?.toSet().orEmpty()
            val newCount = if (previousIds.isEmpty()) 0 else (currentIds - previousIds).size
            if (newCount > 0) notifyNewListings(applicationContext, newCount)
            if (currentIds.isNotEmpty()) prefs.edit().putStringSet("known_listing_ids", currentIds).apply()
            Result.success()
        } catch (_: Exception) {
            Result.retry()
        } finally {
            connection?.disconnect()
        }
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

private fun notifyNewListings(context: Context, count: Int) {
    if (Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) manager.createNotificationChannel(NotificationChannel("kamupusula_new_listings", "Yeni ilan bildirimleri", NotificationManager.IMPORTANCE_DEFAULT))
    val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) Notification.Builder(context, "kamupusula_new_listings") else Notification.Builder(context)
    manager.notify(7301, builder.setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("KamuPusula · Yeni ilanlar").setContentText("$count yeni kamu personel ilanı yayımlandı.").setAutoCancel(true).build())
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

private suspend fun fetchListings(query: String): ListingState = withContext(Dispatchers.IO) {
    val base = apiBase()
    if (base.isBlank()) return@withContext ListingState.Failed("KamuPusula sunucu adresi ayarlanmamış.")
    var connection: HttpURLConnection? = null
    try {
        val encoded = URLEncoder.encode(query.trim(), "UTF-8")
        val suffix = if (encoded.isBlank()) "" else "?q=$encoded"
        connection = (URL("$base/listings$suffix").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 10000
            readTimeout = 20000
            setRequestProperty("Accept", "application/json")
        }
        val code = connection.responseCode
        if (code !in 200..299) return@withContext ListingState.Failed("KamuPusula sunucusu HTTP $code döndürdü.")
        val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        val listings = buildList {
            for (i in 0 until json.length()) {
                val item = json.getJSONObject(i)
                val rules = item.optJSONObject("eligibility_rules")
                add(JobListing(
                    item.optInt("id"),
                    item.optString("institution", "Kamu kurumu"),
                    item.optString("title", "Başlıksız ilan"),
                    item.optString("description", ""),
                    item.optString("deadline").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("announcement_start_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("application_start_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("application_end_date").takeIf { it.isNotBlank() && it != "null" },
                    item.optJSONArray("positions")?.let { array -> buildList { for (index in 0 until array.length()) add(array.optString(index)) } } ?: emptyList(),
                    item.optString("source_url", ""),
                    item.optString("last_checked_at", ""),
                    item.optString("recruitment_type").takeIf { it.isNotBlank() && it != "null" },
                    item.optInt("vacancy_count").takeIf { it > 0 },
                    item.optString("application_method").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("pdf_url").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("city").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("institution_type").takeIf { it.isNotBlank() && it != "null" },
                    jsonStringList(rules, "education_levels"),
                    jsonStringList(rules, "departments"),
                    jsonStringList(rules, "kpss_score_types"),
                    rules?.let { if (it.has("kpss_min_score")) it.optDouble("kpss_min_score") else null }
                ))
            }
        }
        if (listings.isEmpty()) ListingState.Failed("KamuPusula'da henüz yönetici tarafından onaylanmış ilan yok.")
        else ListingState.Loaded(listings)
    } catch (e: Exception) {
        ListingState.Failed(e.localizedMessage ?: "KamuPusula sunucusuna bağlanılamadı.")
    } finally {
        connection?.disconnect()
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
    var notificationsEnabled by remember { mutableStateOf(localPrefs.getBoolean("new_listing_notifications", false)) }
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
    val navy = androidx.compose.ui.graphics.Color(0xFF171A2E)
    val muted = androidx.compose.ui.graphics.Color(0xFF5F6378)
    val brand = androidx.compose.ui.graphics.Color(0xFF5B46D9)
    val brandDark = androidx.compose.ui.graphics.Color(0xFF4A36C4)
    val brandSoft = androidx.compose.ui.graphics.Color(0xFFF1EEFD)
    val page = androidx.compose.ui.graphics.Color(0xFFF6F6FB)
    val border = androidx.compose.ui.graphics.Color(0xFFECECF6)
    val white = androidx.compose.ui.graphics.Color(0xFFFFFFFF)
    var selectedTab by remember { mutableStateOf(if (localPrefs.getBoolean("profile_completed", false)) "İlanlar" else "Profil") }
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = brand, onPrimary = white, primaryContainer = brandSoft, onPrimaryContainer = brandDark,
            secondary = brandDark, onSecondary = white, secondaryContainer = brandSoft, onSecondaryContainer = brandDark,
            background = page, surface = white, surfaceVariant = androidx.compose.ui.graphics.Color(0xFFF4F4FB),
            onBackground = navy, onSurface = navy, onSurfaceVariant = muted,
            outline = border, outlineVariant = border
        )
    ) {
        Scaffold(
            containerColor = page,
            bottomBar = {
                if (selected == null) NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                    listOf("İlanlar", "Favoriler", "Profil").forEach { tab ->
                        NavigationBarItem(
                            selected = selectedTab == tab,
                            onClick = { selectedTab = tab },
                            icon = { Text(when(tab) { "İlanlar" -> "⌂"; "Favoriler" -> "♡"; else -> "◉" }) },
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
                Spacer(Modifier.height(20.dp))
                Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Surface(color = brand, shape = RoundedCornerShape(13.dp), modifier = Modifier.size(42.dp)) {
                        Box(contentAlignment = androidx.compose.ui.Alignment.Center) { Text("KP", color = androidx.compose.ui.graphics.Color.White, fontWeight = FontWeight.Bold) }
                    }
                    Column(Modifier.weight(1f)) {
                        Text("KamuPusula", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = navy)
                        Text("Kamu kariyerinin pusulası", style = MaterialTheme.typography.labelSmall, color = muted)
                    }
                    TextButton(onClick = { refreshKey++ }) { Text("Yenile") }
                }
                Spacer(Modifier.height(18.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column {
                        Text(
                            when (selectedTab) {
                                "Favoriler" -> "Kayıtlı ilanlar"
                                "Profil" -> "Kişisel profil"
                                else -> "Merhaba"
                            },
                            style = MaterialTheme.typography.headlineMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onBackground
                        )
                        Text(
                            when (selectedTab) {
                                "Favoriler" -> "Kaydettiğin fırsatları takip et"
                                "Profil" -> "Sana uygun ilanları bulalım"
                                else -> "Sana uygun yeni ilanlar"
                            },
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    if (selectedTab == "İlanlar") Surface(color = androidx.compose.ui.graphics.Color(0xFFF1EEFD), shape = RoundedCornerShape(50)) {
                        Text("● Güncel ilanlar", Modifier.padding(horizontal = 10.dp, vertical = 7.dp), color = brand, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold)
                    }
                }
                Spacer(Modifier.height(18.dp))
                if (selectedTab == "Profil") {
                    Column(
                        Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Card(colors = CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color(0xFFF1EEFD)), shape = RoundedCornerShape(18.dp)) {
                            Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Text("KPSS PROFİL KARTI", style = MaterialTheme.typography.labelSmall, color = brand, fontWeight = FontWeight.Bold)
                                Text(if (profileKpssScore.isBlank()) "KPSS puanını ekle" else "KPSS ${profileKpssYear.ifBlank { "—" }} · ${profileKpssType.ifBlank { "Puan türü seçilmedi" }}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold, color = navy)
                                Text(if (profileKpssScore.isBlank()) "Puanını ve eğitim bilgilerini kaydet; ilan eşleşmelerini kişiselleştir." else "Puanın: $profileKpssScore · Eğitim: ${profileEducation.ifBlank { "Belirtilmedi" }}", style = MaterialTheme.typography.bodySmall, color = muted)
                            }
                        }
                        Text("İlan tercihlerin", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Text("Bilgilerin bu cihazda saklanır. Eşleşme yüzdesi ilan metaverisine göre tahminidir; kesin başvuru uygunluğu değildir.", style = MaterialTheme.typography.bodySmall, color = muted)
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
                        Card(shape = RoundedCornerShape(16.dp)) {
                            Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("Yeni ilan bildirimleri", fontWeight = FontWeight.SemiBold)
                                Text("Yeni ilanlar uygulamaya geldiğinde telefonuna bildirim gönder.", style = MaterialTheme.typography.bodySmall, color = muted)
                                Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                                    Text(if (notificationsEnabled) "Bildirimler açık" else "Bildirimler kapalı", color = muted)
                                    Switch(checked = notificationsEnabled, onCheckedChange = { enabled ->
                                        if (enabled && Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) (context as? Activity)?.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 7401)
                                        notificationsEnabled = enabled
                                        localPrefs.edit().putBoolean("new_listing_notifications", enabled).apply()
                                    })
                                }
                            }
                        }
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
                        Text(if (selectedTab == "Favoriler") "Kaydedilen ilanlar" else "Yayımlanmış ilanlar",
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
                            val currentIds = current.listings.map { it.id.toString() }.toSet()
                            LaunchedEffect(currentIds, notificationsEnabled, searchText) {
                                if (searchText.isBlank()) {
                                    val previousIds = localPrefs.getStringSet("known_listing_ids", emptySet())?.toSet().orEmpty()
                                    val newCount = if (previousIds.isEmpty()) 0 else (currentIds - previousIds).size
                                    if (notificationsEnabled && newCount > 0) notifyNewListings(context, newCount)
                                    if (currentIds.isNotEmpty()) localPrefs.edit().putStringSet("known_listing_ids", currentIds).apply()
                                }
                            }
                            val favoriteIds = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
                            val filtered = current.listings.filter { item ->
                                (selectedTab != "Favoriler" || favoriteIds.contains(item.id.toString())) &&
                                (cityFilter.isBlank() || (!item.city.isNullOrBlank() && item.city.contains(cityFilter.trim(), ignoreCase = true))) &&
                                (institutionFilter.isBlank() || item.institution.contains(institutionFilter.trim(), ignoreCase = true)) &&
                                (profileEducation.isBlank() || item.allowedEducation.any { it.equals(profileEducation.trim(), ignoreCase = true) }) &&
                                (profileDepartment.isBlank() || item.allowedDepartments.any { it.equals(profileDepartment.trim(), ignoreCase = true) }) &&
                                (profileKpssType.isBlank() || item.allowedKpssTypes.any { it.equals(profileKpssType.trim(), ignoreCase = true) }) &&
                                (profileKpssScore.isBlank() || (item.minKpssScore != null && (profileKpssScore.replace(',', '.').toDoubleOrNull() ?: 0.0) >= item.minKpssScore))
                            }
                            if (filtered.isEmpty()) {
                                InfoPanel(
                                    if (selectedTab == "Favoriler") "Henüz kayıtlı ilan yok" else "Bu filtrelerle ilan bulunamadı",
                                    if (selectedTab == "Favoriler") "Beğendiğin ilanları detay sayfasından kaydedebilirsin."
                                    else "Profilindeki şehir veya kurum tercihlerini değiştirebilir ya da filtreleri temizleyebilirsin.",
                                    if (selectedTab == "Favoriler") ({ selectedTab = "İlanlar" }) else ({ selectedTab = "Profil" })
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
                                                        val bg = when { days == null -> androidx.compose.ui.graphics.Color(0xFFF0EFF5)
                                                            days <= 3 -> androidx.compose.ui.graphics.Color(0xFFFDF1F0)
                                                            days <= 14 -> androidx.compose.ui.graphics.Color(0xFFFFF4E6)
                                                            else -> androidx.compose.ui.graphics.Color(0xFFE3F4EA) }
                                                        val fg = when { days == null -> muted; days <= 3 -> androidx.compose.ui.graphics.Color(0xFFB32A20)
                                                            days <= 14 -> androidx.compose.ui.graphics.Color(0xFF8A5208)
                                                            else -> androidx.compose.ui.graphics.Color(0xFF1B6B3A) }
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
                                                listing.vacancyCount?.let { Text("Kontenjan: $it kişi", style = MaterialTheme.typography.labelSmall, color = muted) }
                                                profileMatchPercent(listing, cityFilter, profileEducation, profileDepartment, profileKpssType, profileKpssScore)?.let { percent ->
                                                    Row(Modifier.fillMaxWidth(), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                                        Text("Profil eşleşmesi", style = MaterialTheme.typography.labelSmall, color = muted)
                                                        Text("%$percent", style = MaterialTheme.typography.labelMedium, color = brand, fontWeight = FontWeight.Bold)
                                                        LinearProgressIndicator(progress = { percent / 100f }, modifier = Modifier.weight(1f), color = brand, trackColor = androidx.compose.ui.graphics.Color(0xFFECECF6))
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

private fun profileMatchPercent(listing: JobListing, city: String, education: String, department: String, kpssType: String, kpssScore: String): Int? {
    val checks = mutableListOf<Boolean>()
    if (city.isNotBlank()) checks += !listing.city.isNullOrBlank() && listing.city.contains(city.trim(), ignoreCase = true)
    if (education.isNotBlank()) checks += listing.allowedEducation.any { it.equals(education.trim(), ignoreCase = true) }
    if (department.isNotBlank()) checks += listing.allowedDepartments.any { it.equals(department.trim(), ignoreCase = true) }
    if (kpssType.isNotBlank()) checks += listing.allowedKpssTypes.any { it.equals(kpssType.trim(), ignoreCase = true) }
    if (kpssScore.isNotBlank()) { val score = kpssScore.replace(',', '.').toDoubleOrNull(); checks += score != null && listing.minKpssScore != null && score >= listing.minKpssScore }
    return if (checks.isEmpty()) null else (checks.count { it }.toDouble() / checks.size * 100).toInt()
}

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
                listing.announcementStartDate?.let { Text("İlan başlangıç tarihi: $it") }
                listing.applicationStartDate?.let { Text("Başvuru başlangıç tarihi: $it") }
                (listing.applicationEndDate ?: listing.deadline)?.let { Text("Başvuru bitiş tarihi: $it") }
                listing.vacancyCount?.let { Text("Toplam kontenjan: $it kişi") }
                listing.minKpssScore?.let { Text("En düşük KPSS puanı: $it") }
                if (listing.positions.isNotEmpty()) {
                    HorizontalDivider()
                    Text("Kadro dağılımı", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                    listing.positions.forEach { position -> Text("• $position", style = MaterialTheme.typography.bodyMedium) }
                }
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
                Text("İlan PDF'sini aç")
            }
        }
        OutlinedButton(onClick = { runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(listing.sourceUrl))) } }, modifier = Modifier.fillMaxWidth()) {
            Text("MemuRobotu ilan detayını aç")
        }
        val key = listing.id.toString()
        val favorites = localPrefs.getStringSet("favorite_ids", emptySet()) ?: emptySet()
        val favorite = favorites.contains(key)
        OutlinedButton(onClick = {
            val updated = favorites.toMutableSet()
            if (favorite) updated.remove(key) else updated.add(key)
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
