package tr.com.kamupusula.ui.components

import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.heightIn
import androidx.compose.ui.unit.dp

/**
 * A consistent visual and language cue for actions that leave KamuPusula.
 */
@Composable
fun ExternalLinkButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    prominent: Boolean = false
) {
    if (prominent) {
        Button(
            onClick = onClick,
            modifier = modifier.heightIn(min = 54.dp)
        ) {
            Text("Dış bağlantıyı aç  ↗")
        }
    } else {
        OutlinedButton(
            onClick = onClick,
            modifier = modifier.heightIn(min = 50.dp)
        ) {
            Text("Dış bağlantıyı aç  ↗")
        }
    }
}
