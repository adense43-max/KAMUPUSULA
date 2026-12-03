package tr.com.kamupusula

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

private data class JobListing(
    val id: Int, val institution: String, val title: String, val description: String,
    val deadline: String?, val sourceUrl: String, val lastCheckedAt: String
)
private sealed interface ListingState {
    data object Loading : ListingState
    data class Loaded(val listings: List<JobListing>) : ListingState
    data class Failed(val message: String) : ListingState
    data object NotConfigured : ListingState
}
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KamuPusulaApp() }
    }
}
private suspend fun fetchListings(query: String): ListingState = withContext(Dispatchers.IO) {
    val baseUrl = BuildConfig.API_BASE_URL.trim().trimEnd('/')
    if (baseUrl.isBlank()) return@withContext ListingState.NotConfigured
    var connection: HttpURLConnection? = null
    try {
        val encodedQuery = URLEncoder.encode(query.trim(), "UTF-8")
        val suffix = if (encodedQuery.isBlank()) "" else "?q=$encodedQuery"
        connection = (URL("$baseUrl/listings$suffix").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"; connectTimeout = 10000; readTimeout = 15000
            setRequestProperty("Accept", "application/json")
        }
        val code = connection.responseCode
        if (code !in 200..299) return@withContext ListingState.Failed("Sunucu yanıtı: HTTP $code")
        val json = JSONArray(connection.inputStream.bufferedReader().use { it.readText() })
        val results = buildList {
            for (index in 0 until json.length()) {
                val item = json.getJSONObject(index)
                add(JobListing(item.optInt("id"), item.optString("institution", "Kamu kurumu"),
                    item.optString("title", "Başlıksız ilan"), item.optString("description", ""),
                    item.optString("deadline").takeIf { it.isNotBlank() && it != "null" },
                    item.optString("source_url", ""), item.optString("last_checked_at", "")))
            }
        }
        ListingState.Loaded(results)
    } catch (error: Exception) {
        ListingState.Failed(error.localizedMessage ?: "Bağlantı kurulamadı.")
    } finally { connection?.disconnect() }
}
@Composable
private fun KamuPusulaApp() {
    var searchText by remember { mutableStateOf("") }
    var refreshKey by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf<JobListing?>(null) }
    val state by produceState<ListingState>(ListingState.Loading, searchText, refreshKey) {
        value = ListingState.Loading
        value = fetchListings(searchText)
    }
    MaterialTheme {
        Scaffold { padding ->
            Column(Modifier.fillMaxSize().padding(padding).padding(20.dp)) {
                Text("KamuPusula", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Bold)
                Text("Kamu personeli ilanlarını tek yerde takip et")
                Spacer(Modifier.height(16.dp))
                OutlinedTextField(value = searchText, onValueChange = { searchText = it },
                    modifier = Modifier.fillMaxWidth(), singleLine = true, label = { Text("İlan veya kurum ara") })
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Yayımlanmış ilanlar", style = MaterialTheme.typography.titleLarge)
                    TextButton(onClick = { refreshKey++ }) { Text("Yenile") }
                }
                when (val current = state) {
                    ListingState.Loading -> { LinearProgressIndicator(Modifier.fillMaxWidth()); Text("İlanlar yükleniyor…") }
                    ListingState.NotConfigured -> InfoPanel("Sunucu bağlantısı henüz ayarlanmadı",
                        "API adresi tanımlandığında onaylanmış gerçek ilanlar burada listelenecek. Örnek ilan gösterilmiyor.")
                    is ListingState.Failed -> InfoPanel("İlanlar alınamadı", current.message) { refreshKey++ }
                    is ListingState.Loaded -> {
                        if (current.listings.isEmpty()) InfoPanel("Henüz ilan bulunamadı", "Aramanı değiştir veya daha sonra yeniden dene.")
                        else {
                            Text("${current.listings.size} ilan bulundu", style = MaterialTheme.typography.labelMedium)
                            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                items(current.listings, key = { it.id }) { listing ->
                                    Card(Modifier.fillMaxWidth().clickable { selected = listing }) {
                                        Column(Modifier.padding(16.dp)) {
                                            Text(listing.institution, style = MaterialTheme.typography.labelLarge)
                                            Text(listing.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                            listing.deadline?.let { Text("Son başvuru: $it", style = MaterialTheme.typography.bodySmall) }
                                            if (listing.lastCheckedAt.isNotBlank()) Text("Son kontrol: ${listing.lastCheckedAt}", style = MaterialTheme.typography.bodySmall)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        selected?.let { listing ->
            AlertDialog(onDismissRequest = { selected = null }, title = { Text(listing.title) },
                text = { Column {
                    Text(listing.institution, fontWeight = FontWeight.SemiBold)
                    if (listing.description.isNotBlank()) Text(listing.description)
                    if (listing.sourceUrl.isNotBlank()) Text("Resmî kaynak: ${listing.sourceUrl}", style = MaterialTheme.typography.bodySmall)
                    if (listing.lastCheckedAt.isNotBlank()) Text("Son kontrol: ${listing.lastCheckedAt}", style = MaterialTheme.typography.bodySmall)
                } },
                confirmButton = { TextButton(onClick = { selected = null }) { Text("Kapat") } })
        }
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
